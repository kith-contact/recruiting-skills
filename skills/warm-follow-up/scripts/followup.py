#!/usr/bin/env python3
"""State, safety checks and API calls for the warm-follow-up skill. Standard library only.

Claude does the judgment (who fits, what to say). This script keeps the records and refuses
unsafe sends. All personal data lives in ~/.warm-follow-up (or $WARM_HOME), never in the repo.

    python3 followup.py <command> --help
"""
import argparse
import contextlib
import datetime
import fcntl
import hashlib
import html
import json
import os
import pathlib
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request

SKILL_DIR = pathlib.Path(__file__).resolve().parents[1]
USER_AGENT = "warm-follow-up/0.1"
NOTE_MAX = 300
LIVE_SAFE_STATUSES = ("DRAFT",)  # a paused campaign sends once someone resumes it
CONTACTED = ("sending", "queued", "sent", "accepted", "replied", "declined", "unknown")
FOREVER = "9999-01-01T00:00:00+00:00"
DEFAULT_SETTINGS = {
    "my_profile_url": "",
    "lookback_days": 7,
    "recontact_days": 90,
    "retention_days": 180,
    "max_requests_per_collect": 40,
    "daily_caps": {"invites": 10, "messages": 20, "heyreach_leads": 20},
    "heyreach": {"list_id": None, "campaign_id": None, "sender_id": None},
}


class Stop(Exception):
    """A refusal or a failure the user needs to read. Printed without a traceback."""


def home():
    return pathlib.Path(os.environ.get("WARM_HOME") or pathlib.Path.home() / ".warm-follow-up")


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def stamp():
    return now().isoformat(timespec="seconds")


def parse_time(s):
    return datetime.datetime.fromisoformat(s)


def local_day(s):
    return parse_time(s).astimezone().date()


def settings():
    out = json.loads(json.dumps(DEFAULT_SETTINGS))
    path = home() / "settings.json"
    if path.exists():
        for k, v in json.loads(path.read_text()).items():
            if isinstance(v, dict) and isinstance(out.get(k), dict):
                out[k].update(v)
            else:
                out[k] = v
    return out


def secret(name):
    value = os.environ.get(name)
    path = home() / ".env"
    if not value and path.exists():
        for line in path.read_text().splitlines():
            key, sep, val = line.partition("=")
            if sep and key.strip() == name:
                value = val.strip().strip("\"'")
    if not value:
        raise Stop(f"{name} isn't set. Add it to {path}.")
    return value


def sending_blocked():
    if os.environ.get("WARM_NO_SEND"):
        raise Stop("Sending and approving are switched off in this run (WARM_NO_SEND is set).")


# ---------------------------------------------------------------- store

def empty_store():
    return {"next_id": 1, "people": {}, "suppressed": [], "contacted": {}, "ledger": [],
            "self": []}


@contextlib.contextmanager
def store(write=True):
    """Locked read, then an atomic save. A crash halfway through saves nothing; a Stop is a
    deliberate refusal, so what was recorded before it is kept."""
    root = home()
    if not root.exists():
        raise Stop(f"{root} doesn't exist yet. Run: followup.py init")
    with open(root / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = root / "people.json"
        data = empty_store()
        if path.exists():
            data.update(json.loads(path.read_text()))
        try:
            yield data
        except Stop:
            if write:
                save(data)
            raise
        if write:
            save(data)


def save(data):
    path = home() / "people.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def profile_slug(url):
    m = re.search(r"linkedin\.com/in/([^/?#]+)", url or "", re.I)
    if not m:
        return ""
    slug = urllib.parse.unquote(m.group(1))
    # Internal IDs are case sensitive. Public slugs aren't.
    return slug if slug.startswith("ACoA") else slug.lower()


def clean_url(url):
    slug = profile_slug(url)
    return f"https://www.linkedin.com/in/{urllib.parse.quote(slug)}" if slug else ""


def squash(text):
    return re.sub(r"[^\w]+", "", (text or "").lower())


def keys_for(name, headline, url, actor_id):
    keys = []
    # Only LinkedIn's internal IDs are comparable between sources.
    if str(actor_id or "").startswith("ACoA"):
        keys.append("id:" + str(actor_id))
    slug = profile_slug(url)
    if slug:
        keys.append(("id:" if slug.startswith("ACoA") else "url:") + slug)
    if squash(name) and squash(headline):
        keys.append("nh:" + squash(name) + "|" + squash(headline))
    elif squash(name) and not keys:
        keys.append("n:" + squash(name))
    elif not keys and (name or "").strip():
        keys.append("raw:" + name.strip())
    return keys


def hashed(key):
    return hashlib.sha256(key.encode()).hexdigest()


def is_suppressed(data, person):
    blocked = set(data["suppressed"])
    return any(hashed(k) in blocked for k in person["keys"])


def strong(keys):
    return {k for k in keys if k.startswith(("id:", "url:"))}


def find_person(data, keys):
    for key in sorted(strong(keys)):
        for p in data["people"].values():
            if key in p["keys"]:
                return p
    # A name match only joins two records when one of them has no ID or link of its own.
    # Otherwise they stay apart, flagged, and sendable() stops both being contacted.
    for key in (k for k in keys if k not in strong(keys)):
        for p in data["people"].values():
            if key in p["keys"] and not (strong(keys) and strong(p["keys"])):
                return p
    return None


def add_signal(data, row, source):
    name = (row.get("name") or "").strip()
    if not name:
        return None
    kind = row.get("signal")
    if kind not in ("commented", "reacted", "viewed"):
        raise Stop(f"signal must be commented, reacted or viewed, got {kind!r} for {name}")
    url = clean_url(row.get("profile_url"))
    headline = (row.get("headline") or "").strip()
    keys = keys_for(name, headline, url, row.get("actor_id"))
    person = find_person(data, keys)
    if not person:
        pid = str(data["next_id"])
        data["next_id"] += 1
        twins = []
        for other in data["people"].values():
            if squash(name) and squash(other["name"]) == squash(name):
                twins.append(other["id"])
                other["same_name_as"].append(pid)
        person = data["people"][pid] = {
            "id": pid, "keys": [], "name": name, "first_name": "", "last_name": "",
            "headline": headline, "company": "", "profile_url": "", "signals": [],
            "fit": None, "fit_reason": "", "connected": None, "message": "", "note": "",
            "state": "new", "approved_hash": "", "history": [], "first_seen": stamp(),
            "last_signal": stamp(), "same_name_as": twins, "contacted_at": "",
            "followup_due": False,
        }
    person["keys"] = sorted(set(person["keys"]) | set(keys))
    # A readable vanity URL beats an internal one.
    if url and url != person["profile_url"] and (
            not person["profile_url"]
            or ("/in/ACoA" in person["profile_url"] and "/in/ACoA" not in url)):
        person["profile_url"] = url
        revoke(person)
    person["headline"] = headline or person["headline"]
    person["company"] = (row.get("company") or "").strip() or person["company"]
    if isinstance(row.get("connected"), bool):
        person["connected"] = row["connected"]
    signal = {"type": kind, "post_url": row.get("post_url") or "",
              "text": (row.get("text") or "")[:600], "source": source}
    ident = (signal["type"], signal["post_url"], signal["text"])
    if ident not in [(s["type"], s["post_url"], s["text"]) for s in person["signals"]]:
        signal["seen_at"] = stamp()
        person["signals"].append(signal)
        person["last_signal"] = signal["seen_at"]
    return person


def rank(person):
    kinds = {s["type"] for s in person["signals"]}
    posts = {s["post_url"] for s in person["signals"] if s["post_url"]}
    if "commented" in kinds:
        return 0
    if len(posts) > 1:
        return 1
    if {"viewed", "reacted"} <= kinds:
        return 2
    if "viewed" in kinds:
        return 3
    return 4


def recent(when, cfg):
    return bool(when) and now() - parse_time(when) < datetime.timedelta(days=cfg["recontact_days"])


def clash(a, b):
    """Could these two records be the same person? Same link, or same name unless the user
    has said they're two people."""
    if a["id"] == b["id"]:
        return False
    if a["profile_url"] and a["profile_url"] == b["profile_url"]:
        return True
    if b["id"] in a.get("distinct", []):
        return False
    return bool(squash(a["name"])) and squash(a["name"]) == squash(b["name"])


def contact_block(data, person, cfg):
    """Why this person mustn't be contacted yet, or an empty string."""
    days = cfg["recontact_days"]
    if recent(person["contacted_at"], cfg) and not person["followup_due"]:
        return f"contacted in the last {days} days"
    remembered = person["keys"] + ["name:" + squash(person["name"])]
    if any(recent(data["contacted"].get(hashed(k)), cfg) for k in remembered):
        return "contacted before their record was purged, or someone with the same name was"
    for other in data["people"].values():
        if recent(other["contacted_at"], cfg) and clash(person, other):
            return (f"may be the same person as id {other['id']}, contacted recently. If the user "
                    f"confirms they're two people: followup.py distinct {person['id']} {other['id']}")
    return ""


def needs_decision(data, person, cfg):
    if is_suppressed(data, person) or contact_block(data, person, cfg):
        return False
    if person["state"] == "new":
        return True
    if person["state"] == "skipped":
        return person["last_signal"] > person.get("decided_at", "")
    if person["state"] in ("sent", "queued", "accepted"):
        return bool(person["contacted_at"]) and person["last_signal"] > person["contacted_at"]
    return False


def approval_hash(person):
    """Covers the words and who they go to."""
    fields = ("name", "first_name", "last_name", "profile_url", "message", "note")
    return hashlib.sha256(json.dumps([person[f] for f in fields]).encode()).hexdigest()


def revoke(person):
    person["approved_hash"] = ""
    if person["state"] == "approved":
        person["state"] = "drafted"
        drop_page()


def begin_send(person):
    person["before_send"] = [person["contacted_at"], person["followup_due"]]
    person["contacted_at"], person["followup_due"] = stamp(), False


def cancel_send(person):
    person["contacted_at"], person["followup_due"] = person.get("before_send") or ["", False]


def drop_page():
    """The copy and paste page is a snapshot. Remove it once it could mislead."""
    with contextlib.suppress(FileNotFoundError):
        (home() / "out" / "send.html").unlink()


def record(person, state, mode="", text="", step=""):
    person["state"] = state
    person["history"].append({"at": stamp(), "state": state, "mode": mode,
                              "step": step, "text": text})


def used_today(data, bucket):
    today = now().astimezone().date()
    return sum(1 for e in data["ledger"] if e["bucket"] == bucket and local_day(e["at"]) == today)


def room(data, cfg, bucket):
    return max(0, cfg["daily_caps"][bucket] - used_today(data, bucket))


def spend_cap(data, person, bucket):
    data["ledger"].append({"at": stamp(), "bucket": bucket, "id": person["id"]})


def refund_cap(data, person, bucket):
    for i in range(len(data["ledger"]) - 1, -1, -1):
        if data["ledger"][i]["id"] == person["id"] and data["ledger"][i]["bucket"] == bucket:
            del data["ledger"][i]
            return


def get(data, pid):
    person = data["people"].get(str(pid))
    if not person:
        raise Stop(f"No person with id {pid}.")
    return person


def sendable(data, person):
    """Reasons this person can't be sent to right now. Empty means go."""
    why = []
    if is_suppressed(data, person):
        why.append("on the suppression list")
    if person["state"] != "approved":
        why.append(f"state is {person['state']}, not approved")
    elif person["approved_hash"] != approval_hash(person):
        why.append("the text or recipient changed after approval")
    block_reason = contact_block(data, person, settings())
    if block_reason:
        why.append(block_reason)
    return why


# ---------------------------------------------------------------- http

class NoRedirect(urllib.request.HTTPRedirectHandler):
    # A redirect would carry the API key to wherever it points.
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, headers, body=None):
    headers = dict(headers, **{"User-Agent": USER_AGENT, "Accept": "application/json"})
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.build_opener(NoRedirect).open(req, timeout=60) as resp:
        text = resp.read().decode()
    return json.loads(text) if text.strip() else {}


# ---------------------------------------------------------------- collect (HarvestAPI)

class Budget:
    def __init__(self, limit):
        self.limit, self.used = limit, 0


def harvest(path, query, budget):
    if budget.used >= budget.limit:
        return None
    base = os.environ.get("HARVESTAPI_URL", "https://api.harvestapi.io").rstrip("/")
    key = secret("HARVESTAPI_KEY")
    budget.used += 1
    url = f"{base}{path}?{urllib.parse.urlencode(query)}"
    try:
        out = request(url, {"X-API-Key": key})
    except urllib.error.HTTPError as e:
        raise Stop(f"HarvestAPI returned {e.code} on {path}. Nothing was retried.")
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise Stop(f"HarvestAPI call failed on {path}: {e}")
    if out.get("error"):
        raise Stop(f"HarvestAPI error on {path}: {str(out['error'])[:200]}")
    return out


def pages(path, query, budget):
    """Yields each page's elements. Yields None once if the request cap cut it short."""
    page, token = 1, None
    while True:
        q = dict(query, page=page)
        if token:
            q["paginationToken"] = token
        out = harvest(path, q, budget)
        if out is None:
            yield None
            return
        elements = out.get("elements") or []
        yield elements
        info = out.get("pagination") or {}
        token = info.get("paginationToken")
        if not elements or page >= (info.get("totalPages") or 1):
            return
        page += 1


def my_posts(profile, days, budget):
    cutoff = (now() - datetime.timedelta(days=days)).timestamp() * 1000
    mine = profile_slug(profile)
    window = "week" if days <= 7 else "month" if days <= 31 else "3months"
    found, ids, cut = [], set(), False
    for elements in pages("/linkedin/profile-posts",
                          {"profile": profile, "scrapePostedLimit": window}, budget):
        if elements is None:
            cut = True
            break
        fresh = [p for p in elements if ((p.get("postedAt") or {}).get("timestamp") or 0) >= cutoff]
        for post in fresh:
            author = ((post.get("author") or {}).get("publicIdentifier") or "").lower()
            if author and author != mine.lower():
                continue  # a repost: its engagers belong to the original author
            own = str((post.get("author") or {}).get("id") or "")
            if author and own.startswith("ACoA"):
                ids.add(own)
            if post.get("linkedinUrl"):
                found.append((post["linkedinUrl"], post.get("engagement") or {}))
        if len(fresh) < len(elements):
            break
    return found, ids, cut


def cmd_collect(args):
    cfg = settings()
    me = cfg["my_profile_url"]
    if not profile_slug(me):
        raise Stop("Set my_profile_url in settings.json first.")
    budget = Budget(args.max_requests or cfg["max_requests_per_collect"])
    cut = False
    with store() as data:
        mine = set(data["self"])
        if args.post:
            posts = [(u, None) for u in args.post]
        else:
            posts, found_ids, cut = my_posts(me, args.days or cfg["lookback_days"], budget)
            mine |= found_ids
        before = len(data["people"])
        read = 0
        for url, engagement in posts:
            complete = True
            for kind, path, count in (("commented", "/linkedin/post-comments", "comments"),
                                      ("reacted", "/linkedin/post-reactions", "likes")):
                if engagement is not None and not engagement.get(count):
                    continue
                for elements in pages(path, {"post": url}, budget):
                    if elements is None:
                        complete, cut = False, True
                        break
                    for e in elements:
                        actor = e.get("actor") or {}
                        link = actor.get("linkedinUrl") or ""
                        if actor.get("author") and str(actor.get("id", "")).startswith("ACoA"):
                            mine.add(actor["id"])
                        if actor.get("author") or "/company/" in link:
                            continue
                        if profile_slug(link) == profile_slug(me) or actor.get("id") in mine:
                            continue
                        add_signal(data, {
                            "name": actor.get("name"), "headline": actor.get("position"),
                            "profile_url": link, "actor_id": actor.get("id"), "signal": kind,
                            "post_url": url, "text": e.get("commentary"),
                        }, "harvestapi")
                    save(data)
            read += complete
        # Your own reaction can arrive before your ID is known.
        data["self"] = sorted(mine)
        for pid, p in list(data["people"].items()):
            if p["state"] == "new" and {"id:" + i for i in mine} & set(p["keys"]):
                del data["people"][pid]
        added = len(data["people"]) - before
    print(f"{read} of {len(posts)} posts read in full. {added} new people. "
          f"{budget.used} HarvestAPI requests.")
    if cut:
        print(f"Stopped at the cap of {budget.limit} requests, so this is partial. "
              "Raise --max-requests to read more.")


def cmd_import(args):
    rows = json.loads(pathlib.Path(args.file).read_text())
    if not isinstance(rows, list):
        raise Stop("The file must hold a JSON list.")
    with store() as data:
        before = len(data["people"])
        for row in rows:
            add_signal(data, row, args.source)
        print(f"{len(rows)} rows read, {len(data['people']) - before} new people.")


# ---------------------------------------------------------------- decide and review

def cmd_candidates(args):
    cfg = settings()
    with store(write=False) as data:
        todo = [p for p in data["people"].values() if needs_decision(data, p, cfg)]
    todo.sort(key=lambda p: (rank(p), p["id"].zfill(8)))
    keys = ("id", "name", "headline", "company", "profile_url", "connected", "signals",
            "same_name_as")
    shown = [dict({k: p[k] for k in keys}, rank=rank(p)) for p in todo[:args.limit]]
    print(json.dumps({"waiting": len(todo), "shown": len(shown), "people": shown}, indent=1))


def cmd_decide(args):
    rows = json.loads(pathlib.Path(args.file).read_text())
    problems = []
    done = 0
    text_fields = ("reason", "first_name", "last_name", "company", "profile_url", "message", "note")
    if not isinstance(rows, list) or not all(
            isinstance(r, dict) and all(r.get(f) is None or isinstance(r[f], str)
                                        for f in text_fields)
            for r in rows):
        raise Stop("The file must hold a JSON list of objects with text values. Nothing saved.")
    with store() as data:
        for row in rows:
            pid = str(row.get("id"))
            person = data["people"].get(pid)
            fit = row.get("fit")
            if not person or fit not in ("yes", "no", "review"):
                problems.append(f"{pid}: unknown id, or fit isn't yes, no or review")
                continue
            if person["state"] in ("sending", "unknown", "declined") or is_suppressed(data, person):
                problems.append(f"{pid}: {person['state']} or suppressed, left alone")
                continue
            if person["state"] in CONTACTED and not needs_decision(data, person, settings()):
                problems.append(f"{pid}: already contacted, left alone")
                continue
            note = (row.get("note") if row.get("note") is not None else person["note"]).strip()
            if len(note) > NOTE_MAX:
                problems.append(f"{pid}: note is {len(note)} characters, the limit is {NOTE_MAX}")
                continue
            if person["state"] == "approved":
                drop_page()
            for field in ("first_name", "last_name", "company"):
                if row.get(field) is not None:
                    person[field] = row[field].strip()
            if row.get("profile_url"):
                person["profile_url"] = clean_url(row["profile_url"]) or person["profile_url"]
                person["keys"] = sorted(set(person["keys"]) |
                                        set(keys_for("", "", person["profile_url"], None)))
            if isinstance(row.get("connected"), bool):
                person["connected"] = row["connected"]
            person["fit"], person["fit_reason"] = fit, (row.get("reason") or "").strip()
            person["message"] = (row.get("message") if row.get("message") is not None
                                 else person["message"]).strip()
            person["note"] = note
            person["approved_hash"] = ""
            person["decided_at"] = stamp()
            if fit == "no":
                person["state"] = "skipped"
            elif fit == "yes" and person["message"]:
                person["state"] = "drafted"
            else:
                person["state"] = "review"
            done += 1
    print(f"{done} decisions saved.")
    for p in problems:
        print("  not saved: " + p)


def one_line(text):
    return re.sub(r"\s+", " ", text or "").strip()


def describe(person):
    lines = [f"## {person['id']}. {one_line(person['name'])} ({person['state']})",
             one_line(person["headline"]) or "(no headline)",
             person["profile_url"] or "(no profile link yet)"]
    for s in person["signals"][-4:]:
        lines.append(f"- {s['type']}" + (f": \"{one_line(s['text'])}\"" if s["text"] else "")
                     + (f" {s['post_url']}" if s["post_url"] else ""))
    lines.append(f"Fit: {person['fit']}. {one_line(person['fit_reason'])}")
    lines.append(f"Connected: {({True: 'yes', False: 'no'}).get(person['connected'], 'unknown')}")
    lines.append(f"Message: {person['message'] or '(none)'}")
    lines.append(f"Request note: {person['note'] or '(none)'}")
    if person["message"] and person["state"] in ("drafted", "review"):
        lines.append(f"To approve exactly this: {person['id']}:{approval_hash(person)[:8]}")
    if person["same_name_as"]:
        lines.append(f"Check: same name as id {', '.join(person['same_name_as'])}")
    return "\n".join(lines)


def cmd_review(args):
    with store(write=False) as data:
        rows = [p for p in data["people"].values()
                if p["state"] in ("drafted", "review", "approved") and not is_suppressed(data, p)]
    rows.sort(key=lambda p: (p["state"] != "drafted", rank(p), p["id"].zfill(8)))
    print(f"{len(rows)} in the queue.\n")
    print("\n\n".join(describe(p) for p in rows))


def cmd_approve(args):
    sending_blocked()
    with store() as data:
        for item in args.codes:
            pid, _, code = item.partition(":")
            person = get(data, pid)
            if is_suppressed(data, person):
                print(f"{pid}: suppressed, not approved")
            elif person["state"] not in ("drafted", "review"):
                print(f"{pid}: state is {person['state']}, not approved")
            elif not person["message"]:
                print(f"{pid}: no message to approve")
            elif code != approval_hash(person)[:8]:
                print(f"{pid}: not approved. Use the id:code shown by review. If you did, the "
                      "text or recipient has changed since, so run review again.")
            else:
                person["state"] = "approved"
                person["approved_hash"] = approval_hash(person)
                print(f"{pid}: approved")


def cmd_skip(args):
    with store() as data:
        for pid in args.ids:
            person = get(data, pid)
            if person["state"] in CONTACTED:
                print(f"{pid}: already {person['state']}, left alone")
                continue
            if person["state"] == "approved":
                drop_page()
            person["state"], person["approved_hash"] = "skipped", ""
            person["decided_at"] = stamp()
            print(f"{pid}: skipped")


# ---------------------------------------------------------------- manual and Crispy

PAGE = """<!doctype html><meta charset="utf-8"><title>Follow-up queue</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{font:16px/1.5 system-ui;max-width:44rem;margin:2rem auto;padding:0 1rem}
section{border:1px solid #ccc;border-radius:8px;padding:1rem;margin:1rem 0}
textarea{width:100%;min-height:4.5rem;font:inherit}button{font:inherit;padding:.3rem .8rem}
small{color:#555}</style>
<h1>Follow-up queue</h1>
<p>Send by hand, then tell Claude who you sent so it's recorded.</p>
__BODY__
<script>document.querySelectorAll('button').forEach(function(b){b.onclick=function(){
var t=b.previousElementSibling;t.select();
if(navigator.clipboard){navigator.clipboard.writeText(t.value)}else{document.execCommand('copy')}
b.textContent='Copied'}})</script>
"""


def box(label, text):
    return (f"<p><b>{label}</b></p><textarea readonly>{html.escape(text)}</textarea>"
            "<button type=button>Copy</button>")


def cmd_page(args):
    cfg = settings()
    with store(write=False) as data:
        rows = [p for p in data["people"].values() if not sendable(data, p)]
        left = {b: room(data, cfg, b) for b in ("invites", "messages")}
    rows.sort(key=lambda p: (rank(p), p["id"].zfill(8)))
    parts, held, listed = [], 0, []
    for p in rows:
        bucket = "messages" if p["connected"] is True else "invites"
        if any(clash(p, other) for other in listed) or left[bucket] < 1:
            held += 1
            continue
        listed.append(p)
        left[bucket] -= 1
        url = p["profile_url"] or ("https://www.linkedin.com/search/results/people/?keywords="
                                   + urllib.parse.quote(p["name"]))
        label = "Open profile" if p["profile_url"] else "Search for this person"
        part = (f"<section><h2>{html.escape(p['id'])}. {html.escape(p['name'])}</h2>"
                f"<small>{html.escape(p['headline'])}</small>"
                f"<p><a href=\"{html.escape(url)}\" target=_blank rel=noopener>{label}</a></p>")
        if p["connected"] is not True and p["note"]:
            part += box("Not connected: request note", p["note"])
        if p["connected"] is not False:
            part += box("Connected: message", p["message"])
        parts.append(part + "</section>")
    out = home() / "out"
    out.mkdir(mode=0o700, exist_ok=True)
    path = out / "send.html"
    made = f"<p><small>Made {html.escape(stamp())}. Make a new page if anything changes.</small></p>"
    path.write_text(PAGE.replace("__BODY__", made + "\n".join(parts or ["<p>Nothing to send.</p>"])))
    os.chmod(path, 0o600)
    print(f"{len(parts)} on the page. Written to {path}")
    if held:
        print(f"{held} more approved but held back by today's caps or a possible duplicate.")


def action_for(person):
    if person["connected"] is True:
        return "message", "messages", person["message"]
    if person["connected"] is False:
        return "invite", "invites", person["note"]
    return "check", "", ""


def cmd_plan(args):
    cfg = settings()
    with store(write=False) as data:
        rows = [p for p in data["people"].values() if not sendable(data, p)]
        left = {b: room(data, cfg, b) for b in ("invites", "messages")}
    rows.sort(key=lambda p: (rank(p), p["id"].zfill(8)))
    plan = [{"id": p["id"], "name": p["name"], "profile_url": p["profile_url"],
             "action": action_for(p)[0]} for p in rows]
    print(json.dumps({"room_today": left, "approved": plan}, indent=1))


def cmd_connected(args):
    with store() as data:
        person = get(data, args.id)
        person["connected"] = args.value == "yes"
    print(f"{args.id}: connected = {args.value}")


def cmd_claim(args):
    """Reserve one send before it happens, so a crash can never lead to a second one."""
    sending_blocked()
    cfg = settings()
    with store() as data:
        person = get(data, args.id)
        why = sendable(data, person)
        if why:
            raise Stop(f"{args.id}: don't send, {'; '.join(why)}.")
        step, bucket, text = action_for(person)
        if step == "check":
            raise Stop(f"{args.id}: connection status is unknown. Check it, then run: "
                       f"followup.py connected {args.id} yes|no")
        if not person["profile_url"]:
            raise Stop(f"{args.id}: no profile link.")
        if step == "message" and not text:
            raise Stop(f"{args.id}: no message.")
        if room(data, cfg, bucket) < 1:
            raise Stop(f"Daily cap for {bucket} is used up.")
        spend_cap(data, person, bucket)
        begin_send(person)
        record(person, "sending", "crispy", text, step)
        drop_page()
        out = {"id": person["id"], "name": person["name"], "profile_url": person["profile_url"],
               "action": step, "text": text}
    print(json.dumps(out, indent=1))


def warn_heyreach(person):
    if any(h["mode"] == "heyreach" for h in person["history"]):
        print(f"{person['id']}: they were pushed to HeyReach. This doesn't remove them. Stop or "
              "delete them in HeyReach too.")


def manual_send(data, cfg, person, args):
    """Record a send made by hand from an approved draft."""
    why = sendable(data, person)
    if why and not args.already:
        raise Stop(f"{person['id']}: not recorded, {'; '.join(why)}. If the user did send it "
                   "anyway, add --already so it's on record.")
    step = args.step or {True: "message", False: "invite"}.get(person["connected"])
    if not step:
        raise Stop(f"{person['id']}: say which went with --step invite or --step message.")
    bucket = "invites" if step == "invite" else "messages"
    if room(data, cfg, bucket) < 1:
        print(f"Note: that's over today's cap for {bucket}.")
    spend_cap(data, person, bucket)
    begin_send(person)
    if args.already:
        return step, ""  # what actually went may differ from what's stored
    return step, person["note"] if step == "invite" else person["message"]


def cmd_mark(args):
    if args.outcome in ("sent", "failed"):
        sending_blocked()
    cfg = settings()
    with store() as data:
        person = get(data, args.id)
        previous = next((h for h in reversed(person["history"]) if h["state"] in
                         ("sending", "queued", "sent", "unknown")), None)
        step = previous["step"] if previous else ""
        in_flight = person["state"] in ("sending", "unknown", "queued")
        if args.outcome in ("sent", "unknown"):
            text = ""
            if not in_flight:
                step, text = manual_send(data, cfg, person, args)
            record(person, args.outcome, args.mode, text, step)
        elif args.outcome == "failed":
            if person["state"] not in ("sending", "unknown"):
                raise Stop(f"{args.id}: only a send that's in flight or unknown can be marked "
                           "failed.")
            cancel_send(person)
            record(person, "drafted", args.mode, step=step)
            person["approved_hash"] = ""
            print("Back to drafted. It needs approving again.")
        elif args.outcome == "accepted":
            if person["state"] not in ("sent", "queued"):
                raise Stop(f"{args.id}: nothing was sent.")
            person["connected"] = True
            record(person, "accepted", args.mode, step=step)
            if step == "invite":
                record(person, "drafted", args.mode)
                person["approved_hash"], person["followup_due"] = "", True
                print("Accepted. The message is back in the queue for you to approve.")
        else:
            record(person, args.outcome, args.mode)
            person["followup_due"] = False
            if args.outcome == "declined":
                for p in [person] + related(data, [person]):
                    suppress_keys(data, p["keys"])
                    print(f"{p['id']}: suppressed")
                    warn_heyreach(p)
                drop_page()
    print(f"{args.id}: {args.outcome}")


def suppress_keys(data, keys):
    data["suppressed"] = sorted(set(data["suppressed"]) | {hashed(k) for k in keys})


def related(data, people):
    """Other records that may be one of these people. Suppression covers them too."""
    return [o for o in data["people"].values()
            if o not in people and any(clash(p, o) for p in people)]


def cmd_suppress(args):
    with store() as data:
        for target in args.targets:
            if profile_slug(target):
                keys = keys_for("", "", target, None)
                match = find_person(data, keys)
                hits = [match] if match else []
                if not match:
                    # Reactors are often stored under an internal link, so fall back to the name.
                    # Suppressing one person too many is the safer mistake.
                    slug = squash(profile_slug(target))
                    for p in data["people"].values():
                        words = [squash(w) for w in p["name"].split() if squash(w)]
                        if (len(words) > 1 and all(w in slug for w in words)
                                and not any(k.startswith("url:") for k in p["keys"])):
                            hits.append(p)
            else:
                hits, keys = [get(data, target)], []
            hits += related(data, hits)
            for p in hits:
                keys = keys + p["keys"]
            if not keys:
                raise Stop(f"Nothing to match on for {target}.")
            suppress_keys(data, keys)
            drop_page()
            print(f"{target}: suppressed for good")
            for p in hits:
                print(f"  covers id {p['id']} {p['name']}")
                warn_heyreach(p)
            if not hits:
                print("  WARNING: nobody stored matches that link. If they're listed under another "
                      "link, run followup.py find <name> and suppress that id too.")


def cmd_distinct(args):
    sending_blocked()  # this loosens a guard, so it's for attended runs only
    with store() as data:
        a, b = get(data, args.first), get(data, args.second)
        for p, other in ((a, b), (b, a)):
            p["distinct"] = sorted(set(p.get("distinct", [])) | {other["id"]})
    print(f"{args.first} and {args.second} are recorded as two different people.")


def cmd_find(args):
    want = squash(args.text)
    with store(write=False) as data:
        for p in data["people"].values():
            if want and (want in squash(p["name"]) or want in squash(p["profile_url"])):
                print(f"{p['id']}  {p['name']}  {p['state']}  {p['profile_url']}"
                      + ("  SUPPRESSED" if is_suppressed(data, p) else ""))


def cmd_status(args):
    cfg = settings()
    with store(write=False) as data:
        counts = {}
        for p in data["people"].values():
            counts[p["state"]] = counts.get(p["state"], 0) + 1
        print(json.dumps({"people": len(data["people"]), "by_state": counts,
                          "suppression_entries": len(data["suppressed"]),
                          "room_today": {b: room(data, cfg, b) for b in cfg["daily_caps"]}},
                         indent=1))
        for p in data["people"].values():
            if p["state"] in ("sending", "unknown"):
                print(f"CHECK BY HAND: {p['id']} {p['name']} is '{p['state']}'. See whether it "
                      "went, then mark it sent or failed.")


def cmd_purge(args):
    cfg = settings()
    days = args.days if args.days is not None else cfg["retention_days"]
    limit = now() - datetime.timedelta(days=days)
    with store() as data:
        old = [pid for pid, p in data["people"].items()
               if p["state"] not in ("sending", "unknown")
               and parse_time(max([p["last_signal"]] + [h["at"] for h in p["history"]])) <= limit]
        for pid in old:
            p = data["people"].pop(pid)
            # Remember, as hashes, who has been contacted, so a purge can't cause a repeat.
            memory = {k: FOREVER if p["state"] == "replied" else p["contacted_at"]
                      for k in p["keys"]}
            # The name covers them coming back under a different kind of link.
            memory["name:" + squash(p["name"])] = p["contacted_at"]
            for key, when in memory.items():
                if when:
                    h = hashed(key)
                    data["contacted"][h] = max(when, data["contacted"].get(h, ""))
        data["contacted"] = {h: w for h, w in data["contacted"].items() if recent(w, cfg)}
        for p in data["people"].values():
            p["same_name_as"] = [i for i in p["same_name_as"] if i in data["people"]]
        # Keep two days of cap entries whatever was asked, so a purge can't reset today's caps.
        keep = min(limit, now() - datetime.timedelta(days=2))
        data["ledger"] = [e for e in data["ledger"] if parse_time(e["at"]) > keep]
    shutil.rmtree(home() / "out", ignore_errors=True)
    shutil.rmtree(home() / "work", ignore_errors=True)
    (home() / "work").mkdir(mode=0o700, exist_ok=True)
    print(f"Deleted {len(old)} people with no activity in {days} days. Hashes are kept for people "
          "who are suppressed, replied or were contacted recently. They're still personal data.")


# ---------------------------------------------------------------- HeyReach

def heyreach(path, body):
    base = os.environ.get("HEYREACH_URL", "https://api.heyreach.io/api/public").rstrip("/")
    return request(base + path, {"X-API-KEY": secret("HEYREACH_API_KEY")}, body)


def heyreach_read(path, body):
    try:
        return heyreach(path, body)
    except urllib.error.HTTPError as e:
        raise Stop(f"HeyReach returned {e.code} on {path}.")
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise Stop(f"HeyReach call failed on {path}: {e}")


def heyreach_all(path, body):
    items, offset = [], 0
    while True:
        page = heyreach_read(path, dict(body, offset=offset, limit=100)).get("items") or []
        items += page
        if len(page) < 100:
            return items
        offset += 100


def cmd_hr_check(args):
    print("This key belongs to the workspace with these LinkedIn senders:")
    for a in heyreach_all("/li_account/GetAll", {}):
        name = f"{a.get('firstName', '')} {a.get('lastName', '')}".strip()
        print(f"  {a.get('id')}  {name}  authIsValid={a.get('authIsValid')}")


def cmd_hr_lists(args):
    for row in heyreach_all("/list/GetAll", {}):
        print(f"  {row.get('id')}  {row.get('name')}")


def cmd_hr_campaigns(args):
    for c in heyreach_all("/campaign/GetAll", {}):
        print(f"  {c.get('id')}  {c.get('status')}  list={c.get('linkedInUserListId')}  {c.get('name')}")


def cmd_hr_create_list(args):
    if len(args.name) > 50:
        raise Stop("HeyReach list names can't be longer than 50 characters.")
    if not args.apply:
        print(f"DRY RUN. Would create the list '{args.name}'. Add --apply to do it.")
        return
    sending_blocked()
    out = heyreach_read("/list/CreateEmptyList", {"name": args.name})
    print(f"Created list {out.get('id') or out.get('listId')}. Put it in settings.json.")


def as_id(settings_hr, name):
    value = settings_hr.get(name)
    if value in (None, ""):
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        raise Stop(f"heyreach.{name} in settings.json must be a number, got {value!r}.")


def hr_lead(person):
    return {"firstName": person["first_name"], "lastName": person["last_name"],
            "profileUrl": person["profile_url"], "companyName": person["company"],
            "position": person["headline"],
            "customUserFields": [{"name": "WARM_MESSAGE", "value": person["message"]},
                                 {"name": "WARM_NOTE", "value": person["note"]}]}


def cmd_hr_push(args):
    cfg = settings()
    hr = {name: as_id(cfg["heyreach"], name) for name in ("list_id", "campaign_id", "sender_id")}
    campaigns = heyreach_all("/campaign/GetAll", {})
    if args.campaign:
        campaign = next((c for c in campaigns if str(c.get("id")) == str(hr["campaign_id"])), None)
        if not campaign or not hr["sender_id"]:
            raise Stop("Set heyreach.campaign_id and heyreach.sender_id in settings.json.")
        if campaign.get("status") != "IN_PROGRESS":
            raise Stop(f"That campaign is {campaign.get('status')}. HeyReach only takes new leads "
                       "straight into a running one. Push to its list instead.")
        live = [campaign]
        target = f"running campaign {campaign.get('id')} '{campaign.get('name')}'"
    else:
        if not hr["list_id"]:
            raise Stop("Set heyreach.list_id in settings.json.")
        live = [c for c in campaigns if str(c.get("linkedInUserListId")) == str(hr["list_id"])
                and c.get("status") not in LIVE_SAFE_STATUSES]
        target = f"list {hr['list_id']}"
    with store() as data:
        ready, held = [], []
        for p in sorted(data["people"].values(), key=lambda p: (rank(p), p["id"].zfill(8))):
            if p["state"] != "approved":
                continue
            why = sendable(data, p)
            if not p["first_name"] or not p["last_name"]:
                why.append("needs a first and last name (HeyReach can drop it without an error)")
            if not p["profile_url"]:
                why.append("no profile link")
            if not p["note"]:
                why.append("no request note")
            if not why and any(clash(p, other) for other, _ in ready):
                why.append("may be the same person as another in this batch")
            (held if why else ready).append((p, why))
        cap = room(data, cfg, "heyreach_leads")
        ready = [p for p, _ in ready][:cap]
        for p, why in held:
            print(f"HELD {p['id']} {p['name']}: {'; '.join(why)}")
        print(f"{len(ready)} ready for {target}. Room today: {cap}.")
        for p in ready:
            print(f"  {p['id']} {p['name']}\n     note: {p['note']}\n     message: {p['message']}")
        if live:
            names = ", ".join(f"{c.get('name')} ({c.get('status')})" for c in live)
            print(f"WARNING: this feeds a campaign that may send without further action: {names}")
        if not args.apply:
            print("DRY RUN. Nothing was sent to HeyReach. Add --apply to push.")
            return
        sending_blocked()
        if live and not args.into_running:
            raise Stop("Nothing pushed. Add --into-running if you want these to go out.")
        if not ready:
            return
        for p in ready:
            spend_cap(data, p, "heyreach_leads")
            begin_send(p)
            record(p, "sending", "heyreach", p["message"], "push")
        save(data)
        drop_page()
        leads = [hr_lead(p) for p in ready]
        try:
            if args.campaign:
                out = heyreach("/campaign/AddLeadsToCampaignV2", {
                    "campaignId": hr["campaign_id"],
                    "accountLeadPairs": [{"linkedInAccountId": hr["sender_id"], "lead": x}
                                         for x in leads]})
            else:
                out = heyreach("/list/AddLeadsToListV2", {"listId": hr["list_id"], "leads": leads})
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500 and e.code not in (408, 409, 429):
                for p in ready:
                    refund_cap(data, p, "heyreach_leads")
                    cancel_send(p)
                    record(p, "approved", "heyreach")
                raise Stop(f"HeyReach rejected the push ({e.code}). Nothing was added.")
            for p in ready:
                record(p, "unknown", "heyreach", step="push")
            raise Stop(f"HeyReach returned {e.code}. Check HeyReach before doing anything else.")
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            for p in ready:
                record(p, "unknown", "heyreach", step="push")
            raise Stop(f"No clear answer from HeyReach ({e}). Check HeyReach before doing "
                       "anything else.")
        accepted = (out.get("addedLeadsCount") or 0) + (out.get("updatedLeadsCount") or 0)
        sure = accepted == len(ready) and not out.get("failedLeadsCount")
        for p in ready:
            record(p, "queued" if sure else "unknown", "heyreach", step="push")
        if sure:
            print(f"HeyReach took all {accepted}.")
        else:
            print(f"HeyReach confirmed {accepted} of {len(ready)}. All are marked unknown. "
                  "Check HeyReach, then mark each sent or failed.")


# ---------------------------------------------------------------- setup

def cmd_init(args):
    root = home()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    for folder in (root, root / "work", root / "out"):
        folder.mkdir(mode=0o700, exist_ok=True)
        os.chmod(folder, 0o700)
    for name, target in (("settings.json", "settings.json"), ("icp.md", "icp.md"),
                         ("voice.md", "voice.md"), ("env.example", ".env")):
        dest = root / target
        if not dest.exists():
            shutil.copy(SKILL_DIR / "templates" / name, dest)
            os.chmod(dest, 0o600)
            print(f"created {dest}")
        else:
            print(f"kept    {dest}")


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)

    def add(name, fn, help_, parent=sub):
        p = parent.add_parser(name, help=help_)
        p.set_defaults(fn=fn)
        return p

    add("init", cmd_init, "create your private data folder")
    p = add("collect", cmd_collect, "pull comments and reactions through HarvestAPI (billed)")
    p.add_argument("--days", type=int)
    p.add_argument("--post", action="append", help="read this post only (repeatable)")
    p.add_argument("--max-requests", type=int)
    p = add("import", cmd_import, "add people from a JSON file (pasted viewers, Crispy results)")
    p.add_argument("file")
    p.add_argument("--source", default="paste")
    p = add("candidates", cmd_candidates, "people waiting for a fit decision and a draft")
    p.add_argument("--limit", type=int, default=30)
    add("decide", cmd_decide, "save fit decisions and drafts from a JSON file").add_argument("file")
    add("review", cmd_review, "show the queue")
    add("approve", cmd_approve, "approve drafts, as id:code from review").add_argument(
        "codes", nargs="+")
    add("find", cmd_find, "look someone up by name or link").add_argument("text")
    two = add("distinct", cmd_distinct, "record that two same named records are two people")
    two.add_argument("first")
    two.add_argument("second")
    add("skip", cmd_skip, "skip people this time").add_argument("ids", nargs="+")
    add("page", cmd_page, "write the copy and paste page")
    add("plan", cmd_plan, "approved people and room under today's caps")
    p = add("connected", cmd_connected, "record whether you're connected")
    p.add_argument("id")
    p.add_argument("value", choices=["yes", "no"])
    add("claim", cmd_claim, "reserve one Crispy send").add_argument("id")
    p = add("mark", cmd_mark, "record what happened")
    p.add_argument("id")
    p.add_argument("outcome", choices=["sent", "failed", "unknown", "accepted", "replied", "declined"])
    p.add_argument("--mode", default="manual")
    p.add_argument("--step", choices=["invite", "message"])
    p.add_argument("--already", action="store_true",
                   help="record a send that happened although the script no longer shows it approved")
    add("suppress", cmd_suppress, "never contact (id or profile link)").add_argument("targets", nargs="+")
    add("status", cmd_status, "counts and anything stuck")
    add("purge", cmd_purge, "delete old personal data").add_argument("--days", type=int)

    hr = sub.add_parser("heyreach", help="HeyReach").add_subparsers(dest="hr", required=True)
    add("check", cmd_hr_check, "which senders does this key control", hr)
    add("lists", cmd_hr_lists, "show lists", hr)
    add("campaigns", cmd_hr_campaigns, "show campaigns", hr)
    p = add("create-list", cmd_hr_create_list, "create an empty list", hr)
    p.add_argument("name")
    p.add_argument("--apply", action="store_true")
    p = add("push", cmd_hr_push, "push approved people (dry run unless --apply)", hr)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--campaign", action="store_true", help="add straight into a running campaign")
    p.add_argument("--into-running", action="store_true", help="confirm these may send at once")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.fn(args)
    except Stop as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
