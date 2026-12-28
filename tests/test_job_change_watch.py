"""Tests for skills/job-change-watch/scripts/watch.py. Every person and company here is invented."""
import contextlib
import csv
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "job-change-watch" / "scripts"))
import watch  # noqa: E402

TODAY = "2026-12-28"


def role(company, title, start, end=None, current=None):
    return {"company_name": company, "title": title, "start_date": start, "end_date": end,
            "is_current": (end is None) if current is None else current}


class Classify(unittest.TestCase):
    def setUp(self):
        os.environ["JCW_TODAY"] = TODAY
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["JCW_HOME"] = self.tmp.name
        self.on = watch.today()

    def tearDown(self):
        self.tmp.cleanup()

    def kind(self, person, jc):
        return watch.classify(person, jc, self.on)

    def test_role_ended_is_a_move(self):
        p = {"company": "Brightloom", "title": "Chief Revenue Officer"}
        k, ev = self.kind(p, {"status": "moved", "experiences": [
            role("Fernwave", "Chief Revenue Officer", "May 2026"),
            role("Brightloom", "Chief Revenue Officer", "Aug 2023", end="May 2026")]})
        self.assertEqual(k, "moved")
        self.assertEqual(ev["to_company"], "Fernwave")
        self.assertEqual(ev["current_roles"][0]["company"], "Fernwave")

    def test_old_job_left_as_advisor_is_a_move_the_status_missed(self):
        p = {"company": "Quillstack", "title": "GTM Engineering Lead"}
        k, ev = self.kind(p, {"status": "no_change", "experiences": [
            role("Harbor Nine", "Director, GTM Engineering", "Sep 2026"),
            role("Quillstack", "GTM Advisor", "Feb 2025")]})
        self.assertEqual(k, "moved")
        self.assertEqual(ev["to_company"], "Harbor Nine")

    def test_title_already_naming_the_new_job_is_a_record_fix(self):
        p = {"company": "Quillstack", "title": "GTM Engineering @ Harbor Nine | Clay builder"}
        k, ev = self.kind(p, {"status": "no_change", "experiences": [
            role("Harbor Nine", "Director, GTM Engineering", "Sep 2026"),
            role("Quillstack", "GTM Advisor", "Feb 2025")]})
        self.assertEqual(k, "record_fix")
        self.assertEqual(ev["to_company"], "Harbor Nine")

    def test_title_naming_the_job_when_old_role_ended_is_a_record_fix(self):
        p = {"company": "Quillstack", "title": "VP Sales at Harbor Nine"}
        k, _ = self.kind(p, {"experiences": [
            role("Harbor Nine", "VP Sales", "Sep 2026"),
            role("Quillstack", "Sales Director", "Feb 2022", end="Sep 2026")]})
        self.assertEqual(k, "record_fix")

    def test_old_side_project_is_not_news(self):
        p = {"company": "Lanternly", "title": "Co-Founder"}
        k, _ = self.kind(p, {"status": "no_change", "experiences": [
            role("Side Signal", "Founder", "Sep 2024"),
            role("Lanternly", "Co-Founder", "Sep 2023")]})
        self.assertEqual(k, "no_change")

    def test_recent_role_elsewhere_while_still_listed(self):
        p = {"company": "Tallgrass Labs", "title": "Founder"}
        k, ev = self.kind(p, {"status": "no_change", "experiences": [
            role("Tallgrass Labs", "Founder", "Apr 2023"),
            role("Oakridge Data", "GTM Engineer", "Mar 2026")]})
        self.assertEqual(k, "new_role")
        self.assertEqual(ev["to_company"], "Oakridge Data")

    def test_promotion_at_the_same_company(self):
        p = {"company": "Pinecrest", "title": "Director of Revenue Operations"}
        k, ev = self.kind(p, {"status": "no_change", "experiences": [
            role("Pinecrest", "Senior Director of Revenue Operations", "May 2026"),
            role("Pinecrest", "Director of Revenue Operations", "Sep 2022", end="May 2026")]})
        self.assertEqual(k, "title_change")
        self.assertEqual(ev["to_title"], "Senior Director of Revenue Operations")

    def test_headline_style_title_is_not_a_change(self):
        p = {"company": "Pinecrest", "title": "Head of Growth | Building the outbound machine"}
        k, _ = self.kind(p, {"experiences": [role("Pinecrest", "Head of Growth", "Jan 2025")]})
        self.assertEqual(k, "no_change")

    def test_company_names_match_through_marks_and_suffixes(self):
        self.assertTrue(watch.same_company("Heimvale®", "Heimvale"))
        self.assertTrue(watch.same_company("Flowstate.io", "flowstate"))
        self.assertTrue(watch.same_company("Instantly Labs · Full-time", "Instantly Labs Inc"))
        self.assertTrue(watch.same_company("delightful.ai (Parentco)", "delightful.ai"))
        self.assertFalse(watch.same_company("Acme", "Acmeflow"))
        self.assertFalse(watch.same_company("Acme", "Zenith"))

    def test_company_never_in_history(self):
        p = {"company": "Northpine", "title": "VP Sales"}
        k, _ = self.kind(p, {"status": "no_change", "experiences": [role("Southfield", "VP Sales", "2021")]})
        self.assertEqual(k, "not_found")

    def test_no_history_trusts_a_moved_status_only(self):
        p = {"company": "Northpine"}
        self.assertEqual(self.kind(p, {"status": "moved", "new_company": "Eastgate"})[0], "moved")
        self.assertEqual(self.kind(p, {"status": "profile_unavailable"})[0], "unknown")

    def test_dates(self):
        self.assertEqual(str(watch.parse_start("May 2026")), "2026-05-01")
        self.assertEqual(str(watch.parse_start("2025")), "2025-01-01")
        self.assertEqual(str(watch.parse_start("2026-04-01")), "2026-04-01")
        self.assertIsNone(watch.parse_start("Present"))


class Flow(unittest.TestCase):
    def setUp(self):
        os.environ["JCW_TODAY"] = TODAY
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["JCW_HOME"] = self.tmp.name
        self.dir = pathlib.Path(self.tmp.name)
        self.cli("init")

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = watch.main(list(args))
        return code, out.getvalue()

    def write_csv(self, name, rows):
        p = self.dir / name
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        return str(p)

    def people(self):
        return json.loads((self.dir / "people.json").read_text())

    def test_add_dedupes_on_the_profile_link(self):
        f = self.write_csv("a.csv", [
            {"linkedin_url": "https://www.linkedin.com/in/ada-example/?trk=x", "company": "Brightloom",
             "relation": "hiring_manager", "domain": "Brightloom.com"},
            {"linkedin_url": "linkedin.com/in/ADA-example", "company": "", "relation": "", "domain": ""},
            {"linkedin_url": "not a link", "company": "X", "relation": "", "domain": ""}])
        code, out = self.cli("add", f)
        self.assertEqual(code, 0)
        self.assertIn("Added 1, updated 1, skipped 1", out)
        p = self.people()["linkedin.com/in/ada-example"]
        self.assertEqual(p["company"], "Brightloom")       # a blank cell never wipes a value
        self.assertEqual(p["relation"], "hiring_manager")
        self.assertEqual(p["domain"], "brightloom.com")

    def test_bad_relation_is_refused(self):
        f = self.write_csv("a.csv", [{"linkedin_url": "https://linkedin.com/in/x-one", "relation": "friend"}])
        self.assertEqual(self.cli("add", f)[0], 2)

    def test_due_splits_out_people_with_no_domain(self):
        f = self.write_csv("a.csv", [
            {"linkedin_url": "https://linkedin.com/in/p-one", "company": "Brightloom", "domain": "brightloom.com"},
            {"linkedin_url": "https://linkedin.com/in/p-two", "company": "Fernwave", "domain": ""}])
        self.cli("add", f, "--relation", "candidate")
        code, out = self.cli("due")
        info = json.loads(out)
        self.assertEqual((info["due"], info["ready"], info["needs_domain"]), (2, 1, 1))
        with open(info["file"]) as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(rows[0]["current_domain"], "brightloom.com")

    def test_ingest_alerts_once_and_skips_until_due(self):
        f = self.write_csv("a.csv", [{"linkedin_url": "https://linkedin.com/in/p-one", "company": "Brightloom",
                                      "title": "CRO", "domain": "brightloom.com", "relation": "hiring_manager"}])
        self.cli("add", f)
        jc = {"status": "moved", "experiences": [role("Fernwave", "CRO", "Nov 2026"),
                                                  role("Brightloom", "CRO", "2023", end="Nov 2026")]}
        res = self.write_csv("r.csv", [{"id": "linkedin.com/in/p-one", "job_change": json.dumps(jc)}])
        self.cli("ingest", res)
        self.cli("ingest", res)
        alerts = json.loads((self.dir / "alerts.json").read_text())
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["kind"], "moved")
        self.assertEqual(json.loads(self.cli("due")[1])["due"], 0)

    def test_unanswered_rows_stay_due(self):
        f = self.write_csv("a.csv", [{"linkedin_url": "https://linkedin.com/in/p-one", "company": "Brightloom",
                                      "domain": "brightloom.com", "relation": "candidate"}])
        self.cli("add", f)
        res = self.write_csv("r.csv", [{"id": "linkedin.com/in/p-one", "job_change": "", "miss_reason": "missing_input"}])
        self.cli("ingest", res)
        self.assertIsNone(self.people()["linkedin.com/in/p-one"]["last_checked"])

    def test_resolve_update_moves_the_record_and_drops_the_old_domain(self):
        f = self.write_csv("a.csv", [{"linkedin_url": "https://linkedin.com/in/p-one", "company": "Brightloom",
                                      "title": "CRO", "domain": "brightloom.com", "relation": "placed"}])
        self.cli("add", f)
        jc = {"experiences": [role("Fernwave", "VP Sales", "Nov 2026"), role("Brightloom", "CRO", "2023", end="Nov 2026")]}
        self.cli("ingest", self.write_csv("r.csv", [{"id": "linkedin.com/in/p-one", "job_change": json.dumps(jc)}]))
        self.cli("resolve", "1", "done", "--update")
        p = self.people()["linkedin.com/in/p-one"]
        self.assertEqual((p["company"], p["title"]), ("Fernwave", "VP Sales"))
        self.assertNotIn("domain", p)


if __name__ == "__main__":
    unittest.main()
