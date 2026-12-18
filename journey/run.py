"""Run Maya's journey end to end across the three apps.

    python -m journey.run --caresignal http://localhost:8000 \
        --pa-dir ~/projects/pa-requirements-checker --eob-dir ~/projects/eob-explainer \
        [--fhir http://localhost:8080/fhir] [--out out]

1. Record    Maya's history is written to the shared record.
2. Prior auth   The prior-auth checker reads the record and checks her CPAP request.
3. Triage   CareSignal imports her from the record; she reports a fever on chemo day 10;
            the graded report goes back into the record as a QuestionnaireResponse and Task.
4. Claim    The emergency visit and the plan's EOB are added to the record; the EOB
            Explainer reads the EOB from the record and explains it.
5. Report   out/journey.md and out/journey.html, plus the final record as JSON.

Each app runs as itself: CareSignal over its HTTP API, the other two through their own
command-line scripts in their own virtual environments. Nothing here re-implements them.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

from . import record as rec
from .report import write_reports
from .store import FhirStore, MemoryStore, http, resources, wait_for

CHECK_IN = {"fever": 38.4, "fatigue": 1}  # 38.4 °C, and tiredness that limits her day


def _python_for(repo: Path, override: str | None) -> str:
    if override:
        return override
    venv = repo / ".venv" / "bin" / "python"
    return str(venv) if venv.exists() else sys.executable


def _run(cmd: list[str], cwd: Path) -> str:
    out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(cwd / "src")})
    if out.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[1:3])} failed:\n{out.stderr[-2000:]}")
    return out.stdout


def step_prior_auth(store, today: date, pa_dir: Path, pa_python: str, work: Path) -> dict:
    as_of = rec.prior_auth_date(today)
    path = work / "record-for-prior-auth.json"
    path.write_text(json.dumps(store.record()))
    out = json.loads(_run([pa_python, "scripts/check_bundle.py", str(path), "--as-of", as_of.isoformat(),
                           "--json"], pa_dir))
    qr = out["questionnaire_response"]
    qr.update({"id": "maya-cpap-prior-auth", "subject": {"reference": f"Patient/{rec.PATIENT_ID}"},
               "authored": as_of.isoformat()})
    store.put([qr])  # the pre-filled prior-auth questionnaire joins the record
    report = out["gap_report"]
    return {
        "as_of": as_of.isoformat(), "policy": report["policy"], "headline": out["note"]["headline"],
        "items": [{"id": i["link_id"], "status": i["status"], "requirement": out["requirements"][i["link_id"]],
                   "explanation": out["explanations"][i["link_id"]], "evidence": i["evidence"]}
                  for i in report["items"]],
        "written_back": f"QuestionnaireResponse/{qr['id']}",
    }


def step_triage(store, caresignal: str) -> dict:
    cs = caresignal.rstrip("/")
    patient = http("POST", f"{cs}/api/fhir/import", store.record())
    if not patient["activated"]:
        patient = http("POST", f"{cs}/api/patients/{patient['id']}/activate")
    report = http("POST", f"{cs}/api/reports", {"patient_id": patient["id"], "answers": CHECK_IN})
    out = http("GET", f"{cs}/api/reports/{report['id']}/fhir")
    written = [e["resource"] for e in out["entry"]]
    store.put(written)
    return {
        "patient": {k: patient[k] for k in ("id", "name", "age", "diagnosis", "plan", "treatment", "cycle_day")},
        "answers": CHECK_IN, "level": report["level"], "findings": [f["reason"] for f in report["findings"]],
        "respond_by": report["respond_by"], "rules_version": report["rules_version"], "report_id": report["id"],
        "written_back": [f"{r['resourceType']}/{r['id']}" for r in written],
        "caresignal": cs,
    }


def step_claim(store, today: date, eob_dir: Path, eob_python: str, work: Path) -> dict:
    store.put(rec.er_visit(today))
    eobs = resources(store.record(), "ExplanationOfBenefit")
    if len(eobs) != 1:
        raise RuntimeError(f"Expected one EOB in the record, found {len(eobs)}")
    path = work / "eob-from-record.json"
    path.write_text(json.dumps(eobs[0]))
    text = _run([eob_python, "scripts/explain_eob.py", str(path)], eob_dir)
    return {"eob": f"ExplanationOfBenefit/{eobs[0]['id']}", "explanation": text.strip(),
            "lines": len(eobs[0]["item"])}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run Maya's journey across the three apps.")
    ap.add_argument("--caresignal", default="http://localhost:8000")
    ap.add_argument("--fhir", help="FHIR R4 base URL, such as http://localhost:8080/fhir. "
                                   "Without it the record is kept in memory.")
    ap.add_argument("--pa-dir", type=Path, required=True)
    ap.add_argument("--eob-dir", type=Path, required=True)
    ap.add_argument("--pa-python")
    ap.add_argument("--eob-python")
    ap.add_argument("--today", type=date.fromisoformat, default=date.today())
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--wait", type=int, default=300, help="seconds to wait for services to start")
    a = ap.parse_args(argv)
    pa_dir, eob_dir = a.pa_dir.expanduser().resolve(), a.eob_dir.expanduser().resolve()
    a.out.mkdir(parents=True, exist_ok=True)

    store = FhirStore(a.fhir) if a.fhir else MemoryStore()
    if a.fhir:
        print(f"Waiting for the FHIR server at {a.fhir} ...", flush=True)
        wait_for(f"{a.fhir.rstrip('/')}/metadata", "FHIR server", a.wait)
    print(f"Waiting for CareSignal at {a.caresignal} ...", flush=True)
    wait_for(f"{a.caresignal.rstrip('/')}/api/rules", "CareSignal", a.wait)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        print("1/4 Writing Maya's history to the record", flush=True)
        store.put(rec.history(a.today))
        print("2/4 Prior-auth checker: CPAP request", flush=True)
        pa = step_prior_auth(store, a.today, pa_dir, _python_for(pa_dir, a.pa_python), work)
        print(f"    {pa['headline']}", flush=True)
        print("3/4 CareSignal: import, check-in, write back", flush=True)
        tri = step_triage(store, a.caresignal)
        print(f"    {tri['level'].upper()}: {tri['findings'][0]}", flush=True)
        print("4/4 EOB Explainer: the bill for the emergency visit", flush=True)
        claim = step_claim(store, a.today, eob_dir, _python_for(eob_dir, a.eob_python), work)

    final = store.record()
    counts = Counter(e["resource"]["resourceType"] for e in final["entry"])
    result = {"today": a.today.isoformat(), "store": store.name, "prior_auth": pa, "triage": tri,
              "claim": claim, "record": dict(sorted(counts.items()))}
    (a.out / "record.json").write_text(json.dumps(final, indent=2))
    (a.out / "journey.json").write_text(json.dumps(result, indent=2))
    md, html = write_reports(result, a.out)
    print(f"\nDone. Record: {sum(counts.values())} resources in {store.name}.")
    print(f"Report: {html}\n        {md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
