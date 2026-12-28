#!/usr/bin/env python3
"""Records and checks for the job-change-watch skill. Standard library only.

Claude does the judgment (what a move means for the desk, what to say). This script keeps the
watchlist, writes the file a job change check reads, and reads the answer back. It never contacts
anyone and never spends money: the paid check is a separate command the user approves.

All personal data lives in ~/.job-change-watch (or $JCW_HOME), never in the repository.

    python3 watch.py <command> --help
"""
import argparse
import csv
import datetime
import json
import os
import pathlib
import re
import sys
import urllib.parse

DEFAULT_SETTINGS = {
    "recheck_days": 30,           # how long a check stays fresh
    "first_check_window_days": 365,  # on a first check, a role started within this window counts as new
    "max_usd_per_run": 2.0,       # passed to the paid check as its spending cap
    "max_people_per_run": 200,
}
RELATIONS = ("placed", "hiring_manager", "client", "candidate", "other")
ALERT_KINDS = ("moved", "left", "new_role", "title_change", "not_found", "record_fix")
SIDE_TITLE = re.compile(
    r"\b(advis[oe]r|advisory|board|investor|angel|member|mentor|volunteer|fellow|ambassador)\b", re.I)
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
csv.field_size_limit(10 ** 9)


class Stop(Exception):
    """A refusal or failure the user needs to read. Printed without a traceback."""


def home():
    return pathlib.Path(os.environ.get("JCW_HOME") or pathlib.Path.home() / ".job-change-watch")


def today():
    raw = os.environ.get("JCW_TODAY")  # tests pin the date
    return datetime.date.fromisoformat(raw) if raw else datetime.date.today()


def load(name, default):
    p = home() / name
    if not p.exists():
        return default
    return json.loads(p.read_text())


def save(name, data):
    p = home() / name
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True))
    os.chmod(tmp, 0o600)
    tmp.replace(p)


def settings():
    s = dict(DEFAULT_SETTINGS)
    s.update(load("settings.json", {}))
    return s


def need_init():
    if not (home() / "people.json").exists():
        raise Stop(f"No watchlist yet. Run init first. (Looked in {home()})")


# ---------- matching ----------

def person_key(url):
    """Canonical LinkedIn profile key: linkedin.com/in/<slug>, lowercased. None when not a profile."""
    if not url:
        return None
    u = urllib.parse.unquote(url.strip()).lower()
    m = re.search(r"linkedin\.com/in/([^/?#\s]+)", u)
    return f"linkedin.com/in/{m.group(1)}" if m else None


def norm_company(name):
    n = (name or "").lower()
    n = n.split(" · ")[0]
    n = re.sub(r"\(.*?\)", " ", n)
    n = re.sub(r"[®™]", "", n)
    n = re.sub(r"\.(com|io|ai|co|app|so|dev|net|org)\b", " ", n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    n = re.sub(r"\b(inc|llc|ltd|limited|gmbh|corp|corporation|co|plc|sa|bv)\b", " ", n)
    return " ".join(n.split())


def same_company(a, b):
    a, b = norm_company(a), norm_company(b)
    if not a or not b:
        return False
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 4 and long_.startswith(short + " ")


def norm_title(t):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (t or "").lower()).split())


def same_title(recorded, current):
    a, b = norm_title(recorded), norm_title(current)
    if not a or not b:
        return True  # nothing to compare: don't call it a change
    return a == b or a.startswith(b) or b.startswith(a) or b in a


def parse_start(raw):
    """'May 2026', '2025', '2026-04-01' -> date, else None."""
    if not raw:
        return None
    s = str(raw).strip()
    m = re.match(r"^(\d{4})-(\d{2})(?:-(\d{2}))?", s)
    if m:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3) or 1))
    m = re.match(r"^([A-Za-z]{3})[a-z]*\.? (\d{4})$", s)
    if m and m.group(1).lower() in MONTHS:
        return datetime.date(int(m.group(2)), MONTHS[m.group(1).lower()], 1)
    m = re.match(r"^(\d{4})$", s)
    if m:
        return datetime.date(int(m.group(1)), 1, 1)
    return None


def title_names(title, company):
    """True when a headline style title already names the company, as in 'GTM Engineering @ Harbor Nine'."""
    n = norm_company(company)
    if not title or len(n) < 3:
        return False
    t = " " + re.sub(r"[^a-z0-9]+", " ", title.lower()) + " "
    return f" {n} " in t


def is_current(e):
    return bool(e.get("is_current")) or not e.get("end_date")


def classify(person, jc, on):
    """Read one job change answer against what the watchlist recorded.

    Returns (kind, evidence). kind is one of ALERT_KINDS, or 'no_change' or 'unknown'.
    The provider's own status is a hint only: a profile can list the old job as current after a
    move (an advisory role, or a page never updated), so the work history decides.
    """
    exps = [e for e in (jc.get("experiences") or []) if isinstance(e, dict)]
    status = jc.get("status") or jc.get("job_change_status")
    if not exps:
        if status == "moved" and jc.get("new_company"):
            return "moved", {"to_company": jc.get("new_company"), "to_title": jc.get("new_title"),
                             "started": jc.get("date"), "basis": "provider status, no history"}
        return "unknown", {"basis": f"no work history returned (status {status or 'none'})"}

    exps.sort(key=lambda e: parse_start(e.get("start_date")) or datetime.date.min, reverse=True)
    last = person.get("last_checked")
    since = (datetime.date.fromisoformat(last) if last
             else on - datetime.timedelta(days=settings()["first_check_window_days"]))

    at_recorded = [e for e in exps if same_company(e.get("company_name"), person.get("company"))]
    still_there = [e for e in at_recorded if is_current(e)]
    elsewhere_new = [e for e in exps if is_current(e)
                     and not same_company(e.get("company_name"), person.get("company"))
                     and (parse_start(e.get("start_date")) or datetime.date.min) >= since
                     and not SIDE_TITLE.search(e.get("title") or "")]

    current_roles = [{"company": e.get("company_name"), "title": e.get("title"), "started": e.get("start_date")}
                     for e in exps if is_current(e)][:5]

    def ev(e, basis):
        return {"to_company": e.get("company_name"), "to_title": e.get("title"),
                "started": e.get("start_date"), "basis": basis, "current_roles": current_roles}

    if not at_recorded:
        if status == "moved" and jc.get("new_company"):
            return "moved", {"to_company": jc.get("new_company"), "to_title": jc.get("new_title"),
                             "started": jc.get("date"), "basis": "provider status"}
        top = next((e for e in exps if is_current(e)), exps[0])
        return "not_found", ev(top, "the company on record is not in their history: renamed, or the record is wrong")

    def known(e):
        # The recorded title already names this company, so the record knew about this job
        # and only the company field is out of date. That is a record to fix, not a move.
        return title_names(person.get("title"), e.get("company_name"))

    if not still_there:
        nxt = next((e for e in exps if is_current(e)), None)
        if nxt and known(nxt):
            return "record_fix", ev(nxt, "the record's title already names this job; only the company field is stale")
        if nxt:
            return "moved", ev(nxt, "the role at the recorded company has ended")
        return "left", {"basis": "the role at the recorded company has ended, no current role listed",
                        "ended": at_recorded[0].get("end_date")}

    main = still_there[0]
    known_roles = [e for e in exps if is_current(e) and known(e)
                   and not same_company(e.get("company_name"), person.get("company"))]
    if known_roles and SIDE_TITLE.search(main.get("title") or ""):
        return "record_fix", ev(known_roles[0], f"the record's title already names this job and the recorded company is a side role ('{main.get('title')}'); fix the company field")
    elsewhere_new = [e for e in elsewhere_new if not known(e)]
    if elsewhere_new:
        if SIDE_TITLE.search(main.get("title") or ""):
            return "moved", ev(elsewhere_new[0], f"new main role; at the recorded company they are now '{main.get('title')}'")
        return "new_role", ev(elsewhere_new[0], "a new role elsewhere while still listed at the recorded company")
    if not same_title(person.get("title"), main.get("title")):
        return "title_change", {"to_company": main.get("company_name"), "to_title": main.get("title"),
                                "started": main.get("start_date"), "from_title": person.get("title"),
                                "basis": "same company, new title"}
    if status == "moved" and jc.get("new_company"):
        return "moved", {"to_company": jc.get("new_company"), "to_title": jc.get("new_title"),
                         "started": jc.get("date"), "basis": "provider status"}
    return "no_change", {}


# ---------- commands ----------

def cmd_init(a):
    h = home()
    (h / "work").mkdir(parents=True, exist_ok=True)
    os.chmod(h, 0o700)
    if not (h / "settings.json").exists():
        save("settings.json", DEFAULT_SETTINGS)
    for name, empty in (("people.json", {}), ("alerts.json", [])):
        if not (h / name).exists():
            save(name, empty)
    print(f"Ready: {h}")


def cmd_add(a):
    need_init()
    people = load("people.json", {})
    added = updated = skipped = 0
    with open(a.csv, newline="") as f:
        for row in csv.DictReader(f):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            key = person_key(row.get("linkedin_url"))
            if not key:
                skipped += 1
                continue
            rel = (row.get("relation") or a.relation or "other").lower()
            if rel not in RELATIONS:
                raise Stop(f"Unknown relation '{rel}'. Use one of: {', '.join(RELATIONS)}")
            p = people.get(key) or {"linkedin_url": f"https://www.{key}", "added": today().isoformat(),
                                    "last_checked": None}
            for k in ("name", "company", "domain", "title", "ref"):
                if row.get(k):
                    p[k] = row[k].lower() if k == "domain" else row[k]
            if row.get("relation") or a.relation or "relation" not in p:
                p["relation"] = rel
            added += key not in people
            updated += key in people
            people[key] = p
    save("people.json", people)
    print(f"Added {added}, updated {updated}, skipped {skipped} rows with no LinkedIn profile link.")


def cmd_set_domain(a):
    need_init()
    people = load("people.json", {})
    key = person_key(a.linkedin_url)
    if key not in people:
        raise Stop("Not on the watchlist.")
    people[key]["domain"] = a.domain.lower().removeprefix("https://").removeprefix("www.").strip("/")
    save("people.json", people)
    print(f"{people[key].get('name') or key}: domain set to {people[key]['domain']}")


def cmd_due(a):
    need_init()
    s = settings()
    people = load("people.json", {})
    cutoff = today() - datetime.timedelta(days=s["recheck_days"])
    due = [(k, p) for k, p in people.items()
           if not p.get("last_checked") or datetime.date.fromisoformat(p["last_checked"]) <= cutoff]
    limit = min(a.limit or s["max_people_per_run"], s["max_people_per_run"])
    ready = [(k, p) for k, p in due if p.get("domain")][:limit]
    no_domain = [(k, p) for k, p in due if not p.get("domain")]
    work = home() / "work"
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = work / f"due-{stamp}.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "linkedin_url", "current_domain", "company_name", "title"])
        for k, p in ready:
            w.writerow([k, p["linkedin_url"], p["domain"], p.get("company", ""), p.get("title", "")])
    nd = work / "needs-domain.csv"
    with open(nd, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["linkedin_url", "name", "company"])
        for k, p in no_domain:
            w.writerow([p["linkedin_url"], p.get("name", ""), p.get("company", "")])
    print(json.dumps({
        "due": len(due), "ready": len(ready), "needs_domain": len(no_domain),
        "file": str(out), "needs_domain_file": str(nd),
        "result_file": str(work / f"result-{stamp}.csv"),
        "max_usd": s["max_usd_per_run"],
    }, indent=1))


def cmd_ingest(a):
    need_init()
    people = load("people.json", {})
    alerts = load("alerts.json", [])
    open_keys = {(x["person"], x["kind"], norm_company(x.get("to_company"))) for x in alerts if x["state"] == "open"}
    counts = {}
    on = today()
    with open(a.result, newline="") as f:
        for row in csv.DictReader(f):
            key = row.get("id")
            if key not in people:
                continue
            p = people[key]
            raw = row.get("job_change") or ""
            if not raw.strip():
                kind, evid = "unknown", {"basis": row.get("miss_reason") or row.get("validation_status") or "no answer"}
            else:
                try:
                    jc = json.loads(raw)
                except json.JSONDecodeError:
                    kind, evid = "unknown", {"basis": "answer could not be read"}
                else:
                    kind, evid = classify(p, jc, on)
            counts[kind] = counts.get(kind, 0) + 1
            p["last_attempt"] = on.isoformat()
            p["last_result"] = kind
            if kind != "unknown":
                p["last_checked"] = on.isoformat()
            if kind in ALERT_KINDS:
                dedupe = (key, kind, norm_company(evid.get("to_company")))
                if dedupe in open_keys:
                    continue
                open_keys.add(dedupe)
                alerts.append({"id": len(alerts) + 1, "person": key, "name": p.get("name"),
                               "relation": p.get("relation"), "ref": p.get("ref"), "kind": kind,
                               "from_company": p.get("company"), "from_title": p.get("title"),
                               **evid, "found": on.isoformat(), "state": "open"})
    save("people.json", people)
    save("alerts.json", alerts)
    print(json.dumps({"results": counts, "open_alerts": sum(x["state"] == "open" for x in alerts)}, indent=1))


def cmd_alerts(a):
    need_init()
    rows = [x for x in load("alerts.json", []) if a.all or x["state"] == "open"]
    print(json.dumps(rows, indent=1))


def cmd_resolve(a):
    need_init()
    alerts = load("alerts.json", [])
    people = load("people.json", {})
    x = next((x for x in alerts if x["id"] == a.alert_id), None)
    if not x:
        raise Stop(f"No alert {a.alert_id}.")
    x["state"] = a.state
    x["resolved"] = today().isoformat()
    if a.state == "done" and a.update and x["kind"] in ("moved", "title_change", "not_found"):
        p = people[x["person"]]
        if x.get("to_company"):
            if not same_company(x["to_company"], p.get("company")):
                p.pop("domain", None)  # the old domain would anchor the next check to the old employer
            p["company"] = x["to_company"]
        if x.get("to_title"):
            p["title"] = x["to_title"]
        save("people.json", people)
    if a.state == "done" and a.update and x["kind"] == "record_fix":
        p = people[x["person"]]
        p.pop("domain", None)
        p["company"] = x["to_company"]  # the title was right all along, so it stays
        save("people.json", people)
    save("alerts.json", alerts)
    print(f"Alert {a.alert_id}: {a.state}" + (" (watchlist updated)" if a.update else ""))


def cmd_status(a):
    need_init()
    people = load("people.json", {})
    alerts = load("alerts.json", [])
    by_rel = {}
    for p in people.values():
        by_rel[p.get("relation", "other")] = by_rel.get(p.get("relation", "other"), 0) + 1
    print(json.dumps({
        "watching": len(people), "by_relation": by_rel,
        "never_checked": sum(not p.get("last_checked") for p in people.values()),
        "missing_domain": sum(not p.get("domain") for p in people.values()),
        "open_alerts": sum(x["state"] == "open" for x in alerts),
        "settings": settings(),
    }, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="watch.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create the data folder").set_defaults(fn=cmd_init)
    p = sub.add_parser("add", help="add or update people from a CSV")
    p.add_argument("csv")
    p.add_argument("--relation", choices=RELATIONS, help="relation for rows that don't name one")
    p.set_defaults(fn=cmd_add)
    p = sub.add_parser("set-domain", help="record a person's company domain")
    p.add_argument("linkedin_url")
    p.add_argument("domain")
    p.set_defaults(fn=cmd_set_domain)
    p = sub.add_parser("due", help="write the CSV of people due a check")
    p.add_argument("--limit", type=int)
    p.set_defaults(fn=cmd_due)
    p = sub.add_parser("ingest", help="read a job change check's CSV back in")
    p.add_argument("result")
    p.set_defaults(fn=cmd_ingest)
    p = sub.add_parser("alerts", help="list open alerts")
    p.add_argument("--all", action="store_true")
    p.set_defaults(fn=cmd_alerts)
    p = sub.add_parser("resolve", help="close an alert")
    p.add_argument("alert_id", type=int)
    p.add_argument("state", choices=("done", "wrong", "snoozed"))
    p.add_argument("--update", action="store_true", help="also move the watchlist record to the new company")
    p.set_defaults(fn=cmd_resolve)
    sub.add_parser("status", help="counts and settings").set_defaults(fn=cmd_status)
    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except Stop as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
