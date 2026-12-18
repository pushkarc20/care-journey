"""Fast checks with no services: the record is coherent and the report renders.

The full run against HAPI, CareSignal and the two other apps is the e2e job in CI.
"""
import json
import tempfile
import unittest
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from journey import record as rec
from journey.report import markdown, page, write_reports
from journey.store import MemoryStore, resources

TODAY = date(2026, 12, 18)
FIXTURE = Path(__file__).parent / "fixtures" / "journey-example.json"


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.res = rec.history(TODAY) + rec.er_visit(TODAY)

    def test_ids_are_unique_and_everything_points_at_maya(self):
        keys = [f"{r['resourceType']}/{r['id']}" for r in self.res]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual([r["id"] for r in self.res if r["resourceType"] == "Patient"], [rec.PATIENT_ID])
        for r in self.res:
            ref = r.get("subject") or r.get("beneficiary") or r.get("patient")
            if r["resourceType"] != "Patient":
                self.assertEqual(ref, {"reference": f"Patient/{rec.PATIENT_ID}"}, r["id"])

    def test_today_is_day_10_of_the_active_cycle(self):
        active = [r for r in self.res if r["resourceType"] == "CarePlan" and r["status"] == "active"]
        self.assertEqual(len(active), 1)
        start = date.fromisoformat(active[0]["period"]["start"])
        self.assertEqual((TODAY - start).days + 1, 10)

    def test_prior_auth_windows_line_up(self):
        as_of = rec.prior_auth_date(TODAY)
        ahi = next(r for r in self.res if r["id"] == "maya-ahi")
        visit = next(r for r in self.res if r["id"] == "maya-sleep-visit")
        cov = next(r for r in self.res if r["resourceType"] == "Coverage")
        self.assertLessEqual(as_of - date.fromisoformat(ahi["effectiveDateTime"][:10]), timedelta(days=365))
        self.assertLessEqual(as_of - date.fromisoformat(visit["period"]["start"][:10]), timedelta(days=180))
        self.assertTrue(cov["period"]["start"] <= as_of.isoformat() <= cov["period"]["end"])
        self.assertTrue(cov["period"]["start"] <= TODAY.isoformat() <= cov["period"]["end"])

    def test_eob_lines_add_up_to_totals(self):
        eob = next(r for r in self.res if r["resourceType"] == "ExplanationOfBenefit")
        def total(code):
            return next(t["amount"]["value"] for t in eob["total"] if t["category"]["coding"][0]["code"] == code)
        for code in ("submitted", "eligible", "coinsurance", "benefit"):
            lines = sum(a["amount"]["value"] for i in eob["item"] for a in i["adjudication"]
                        if a["category"]["coding"][0]["code"] == code)
            self.assertAlmostEqual(lines, total(code), places=2, msg=code)
        self.assertAlmostEqual(total("eligible"), total("benefit") + total("memberliability"), places=2)

    def test_bundle_carries_the_synthetic_tag(self):
        b = rec.bundle(self.res)
        self.assertIn(rec.SYNTHETIC_TAG, b["meta"]["tag"])
        self.assertEqual(b["type"], "collection")


class StoreTests(unittest.TestCase):
    def test_memory_store_upserts_by_type_and_id(self):
        s = MemoryStore()
        s.put(rec.history(TODAY))
        s.put([{**rec.history(TODAY)[0], "gender": "other"}])
        r = s.record()
        self.assertEqual(Counter(e["resource"]["resourceType"] for e in r["entry"])["Patient"], 1)
        self.assertEqual(resources(r, "Patient")[0]["gender"], "other")
        self.assertIn(rec.SYNTHETIC_TAG, r["meta"]["tag"])


class ReportTests(unittest.TestCase):
    def test_report_renders_every_step(self):
        result = json.loads(FIXTURE.read_text())
        md, html = markdown(result), page(result)
        for text in ("Prior authorization", "RED", "possible neutropenic fever", "87040", "QuestionnaireResponse"):
            self.assertIn(text, md)
        self.assertIn("<!DOCTYPE html>", html)
        self.assertNotIn("<script", html)
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_reports(result, Path(tmp))
            self.assertTrue(all(p.exists() for p in paths))


if __name__ == "__main__":
    unittest.main()
