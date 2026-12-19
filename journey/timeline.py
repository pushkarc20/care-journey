"""The record's timeline: every resource in date order, with the app that wrote it.

Built from the final record alone (each resource's own date and its meta.source),
so it shows what a FHIR server really holds, not what the runner meant to write.
"""
from __future__ import annotations

from datetime import date

from .store import source_of

WRITERS = {  # meta.source short name -> who that stands for in the story
    "care-journey/clinic-ehr": "Clinic EHR (synthetic history)",
    "pa-requirements-checker": "Prior-auth checker",
    "caresignal": "CareSignal",
    "care-journey/health-plan": "Health plan (synthetic claim)",
}
# Same-day order in the story: the check-in comes first, then the visit, then the claim.
ORDER = {"QuestionnaireResponse": 0, "Task": 1, "Encounter": 2, "ExplanationOfBenefit": 3}
TREATMENT = {"367336001": "chemotherapy", "108290001": "radiotherapy"}


def _code(cc: dict | None) -> str:
    return ((cc or {}).get("coding") or [{}])[0].get("code", "")


def _when(r: dict) -> str | None:
    t = r["resourceType"]
    v = {
        "Coverage": (r.get("period") or {}).get("start"),
        "Condition": r.get("onsetDateTime"),
        "Observation": r.get("effectiveDateTime"),
        "Encounter": (r.get("period") or {}).get("start"),
        "CarePlan": (r.get("period") or {}).get("start"),
        "QuestionnaireResponse": r.get("authored"),
        "Task": r.get("authoredOn"),
        "ExplanationOfBenefit": r.get("created"),
    }.get(t)
    return v[:10] if v else None


def _what(r: dict) -> str:
    t = r["resourceType"]
    if t == "Coverage":
        return "Coverage with " + ((r.get("payor") or [{}])[0].get("display") or "the plan") + " starts"
    if t == "Condition":
        return f"Diagnosis recorded: ICD-10-CM {_code(r.get('code'))}"
    if t == "Observation":
        q = r.get("valueQuantity") or {}
        return f"Sleep study: AHI {q.get('value'):g} {q.get('unit', '')}".strip() if q else "Observation"
    if t == "Encounter":
        kind = {"AMB": "Clinic visit", "EMER": "Emergency visit"}.get(_code({"coding": [r.get("class") or {}]}),
                                                                       "Visit")
        if r.get("reasonCode") is None:
            return kind
        return ("Same-day visit" if kind == "Clinic visit" else kind) + " for fever (R50.9)"
    if t == "CarePlan":
        kind = TREATMENT.get(_code((r.get("category") or [{}])[0]), "treatment")
        return f"{r.get('title') or kind} starts ({r.get('status')})"
    if t == "QuestionnaireResponse":
        if r["id"].endswith("prior-auth"):
            return "Prior-auth questionnaire pre-filled from the record"
        level = next((x.get("valueCode") for x in r.get("extension") or [] if x["url"].endswith("triage-level")), "")
        return f"Symptom check-in, graded {level.upper()}".strip()
    if t == "Task":
        out = f"Nurse call-back task, priority {r.get('priority')}"
        status = (r.get("businessStatus") or {}).get("text")
        return f"{out}; {status.lower()}" if status else out
    if t == "ExplanationOfBenefit":
        owed = next((x["amount"]["value"] for x in r.get("total") or []
                     if _code(x.get("category")) == "memberliability"), None)
        return f"Plan's EOB: {len(r.get('item') or [])} lines" + (f", ${owed:,.2f} owed" if owed is not None else "")
    return t


def build(record: dict, today: date) -> list[dict]:
    rows = []
    for e in record["entry"]:
        r = e["resource"]
        when = _when(r)
        if when is None:  # the Patient resource itself has no event date
            continue
        src = source_of(r)
        rows.append({"date": when, "_order": ORDER.get(r["resourceType"], -1), "day": (date.fromisoformat(when) - today).days,
                     "what": _what(r), "ref": f"{r['resourceType']}/{r['id']}",
                     "source": src, "writer": WRITERS.get(src, src)})
    rows.sort(key=lambda x: (x["date"], x["_order"], x["ref"]))
    return [{k: v for k, v in x.items() if k != "_order"} for x in rows]


def writers(record: dict) -> dict[str, int]:
    """How many resources in the record each app wrote."""
    out: dict[str, int] = {}
    for e in record["entry"]:
        w = WRITERS.get(source_of(e["resource"]), source_of(e["resource"]))
        out[w] = out.get(w, 0) + 1
    return dict(sorted(out.items(), key=lambda x: -x[1]))
