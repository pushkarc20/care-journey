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
from journey import timeline
from journey.report import index_page, markdown, page, write_index, write_reports
from journey.store import MemoryStore, resources, source_of, stamp

TODAY = date(2026, 12, 18)
FIXTURE = Path(__file__).parent / "fixtures" / "journey-example.json"
FIXTURE_SAM = Path(__file__).parent / "fixtures" / "journey-example-sam.json"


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
        for p in rec.PERSONAS.values():
            with self.subTest(patient=p.key):
                self._check_eob(next(r for r in rec.visit(TODAY, p) if r["resourceType"] == "ExplanationOfBenefit"))

    def _check_eob(self, eob):
        def total(code):
            return next(t["amount"]["value"] for t in eob["total"] if t["category"]["coding"][0]["code"] == code)
        for code in ("submitted", "eligible", "deductible", "coinsurance", "benefit"):
            lines = sum(a["amount"]["value"] for i in eob["item"] for a in i["adjudication"]
                        if a["category"]["coding"][0]["code"] == code)
            self.assertAlmostEqual(lines, total(code), places=2, msg=code)
        self.assertAlmostEqual(total("eligible"), total("benefit") + total("memberliability"), places=2)

    def test_bundle_carries_the_synthetic_tag(self):
        b = rec.bundle(self.res)
        self.assertIn(rec.SYNTHETIC_TAG, b["meta"]["tag"])
        self.assertEqual(b["type"], "collection")


class SecondPatientTests(unittest.TestCase):
    """Sam's record differs from Maya's in exactly the ways that make the apps branch."""

    def setUp(self):
        self.res = rec.history(TODAY, rec.SAM) + rec.visit(TODAY, rec.SAM)

    def test_ids_are_unique_and_everything_points_at_sam(self):
        keys = [f"{r['resourceType']}/{r['id']}" for r in self.res]
        self.assertEqual(len(keys), len(set(keys)))
        for r in self.res:
            ref = r.get("subject") or r.get("beneficiary") or r.get("patient")
            if r["resourceType"] != "Patient":
                self.assertEqual(ref, {"reference": f"Patient/{rec.SAM.patient_id}"}, r["id"])
        self.assertFalse(set(keys) & {f"{r['resourceType']}/{r['id']}" for r in rec.history(TODAY)})

    def test_no_sleep_study_so_prior_auth_has_a_gap(self):
        self.assertFalse([r for r in self.res if r["resourceType"] == "Observation"])
        self.assertTrue([r for r in self.res if r["resourceType"] == "Condition"
                         and r["code"]["coding"][0]["code"] == "G47.33"])

    def test_on_radiotherapy_not_chemotherapy(self):
        plans = [r for r in self.res if r["resourceType"] == "CarePlan"]
        self.assertEqual([p["category"][0]["coding"][0]["code"] for p in plans], [rec.RADIOTHERAPY])
        self.assertEqual(plans[0]["status"], "active")

    def test_claim_has_deductible_and_a_line_not_covered(self):
        eob = next(r for r in self.res if r["resourceType"] == "ExplanationOfBenefit")
        totals = {t["category"]["coding"][0]["code"]: t["amount"]["value"] for t in eob["total"]}
        self.assertEqual(totals["deductible"], 150.0)
        self.assertEqual(totals["noncovered"], 190.0)
        self.assertEqual(totals["memberliability"], 350.0)
        self.assertAlmostEqual(totals["eligible"], totals["benefit"] + totals["memberliability"], places=2)


class StoreTests(unittest.TestCase):
    def test_writes_are_stamped_with_their_source_and_inputs_are_untouched(self):
        original = rec.history(TODAY)
        stamped = stamp(original, "caresignal")
        self.assertNotIn("meta", original[0])
        self.assertEqual(source_of(stamped[0]), "caresignal")
        self.assertEqual(source_of({"meta": {"source": stamped[0]["meta"]["source"] + "#req-123"}}), "caresignal")
        self.assertEqual(source_of({}), "unknown")

    def test_memory_store_upserts_by_type_and_id(self):
        s = MemoryStore()
        s.put(rec.history(TODAY), "care-journey/clinic-ehr")
        s.put([{**rec.history(TODAY)[0], "gender": "other"}], "care-journey/clinic-ehr")
        r = s.record()
        self.assertEqual(Counter(e["resource"]["resourceType"] for e in r["entry"])["Patient"], 1)
        self.assertEqual(resources(r, "Patient")[0]["gender"], "other")
        self.assertIn(rec.SYNTHETIC_TAG, r["meta"]["tag"])


class TimelineTests(unittest.TestCase):
    def test_timeline_is_in_story_order_with_a_writer_for_every_row(self):
        s = MemoryStore()
        s.put(rec.history(TODAY), "care-journey/clinic-ehr")
        encounter, eob = rec.er_visit(TODAY)
        s.put([encounter], "care-journey/clinic-ehr")
        s.put([eob], "care-journey/health-plan")
        rows = timeline.build(s.record(), TODAY)
        self.assertEqual([r["date"] for r in rows], sorted(r["date"] for r in rows))
        self.assertTrue(all(r["writer"] in timeline.WRITERS.values() for r in rows))
        self.assertEqual(rows[-1]["ref"], "ExplanationOfBenefit/maya-eob")
        self.assertEqual(rows[-1]["day"], 0)
        self.assertIn("$145.00 owed", rows[-1]["what"])
        self.assertEqual(timeline.writers(s.record()),
                         {"Clinic EHR (synthetic history)": 10, "Health plan (synthetic claim)": 1})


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
        self.assertIn("Who wrote what", md)
        self.assertIn("CareSignal", md)

    def test_second_patient_and_comparison_render(self):
        maya, sam = json.loads(FIXTURE.read_text()), json.loads(FIXTURE_SAM.read_text())
        md = markdown(sam)
        for text in ("Sam's care journey", "AMBER", "radiotherapy", "Missing", "not covered"):
            self.assertIn(text, md)
        self.assertIn('class="pill amber"', page(sam))
        idx = index_page([maya, sam])
        for text in ("Maya Rao", "Sam Okafor", "RED", "AMBER", "$145.00 owed", "$350.00 owed"):
            self.assertIn(text, idx)
        self.assertNotIn("<script", idx)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(write_index([maya, sam], Path(tmp)).exists())
            self.assertTrue((Path(tmp) / "index.md").exists())


if __name__ == "__main__":
    unittest.main()
