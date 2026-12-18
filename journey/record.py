"""Maya's record: one fictional patient, written as FHIR R4.

Every date is relative to `today`, so the story always ends today and the apps'
date windows (cycle day, look-back periods) line up whenever it is run.

The record is in two parts:
- history(): everything before today (coverage, sleep apnoea work-up, breast
  cancer diagnosis, chemotherapy cycles).
- er_visit(): what today's fever leads to (an emergency encounter and,
  later, the plan's Explanation of Benefit for it).

All names, identifiers, amounts and dates are invented. Codes are public
code-system identifiers only (ICD-10-CM, LOINC, SNOMED CT, CPT codes without
descriptions).
"""
from __future__ import annotations

from datetime import date, timedelta

PATIENT_ID = "maya-rao"
SYNTHETIC_TAG = {  # the tag the prior-auth checker requires before it reads anything
    "system": "https://github.com/pushkarc20/pa-requirements-checker/data-origin",
    "code": "synthetic",
}
ICD10 = "http://hl7.org/fhir/sid/icd-10-cm"
CLINICAL = "http://terminology.hl7.org/CodeSystem/condition-clinical"
VERIFICATION = "http://terminology.hl7.org/CodeSystem/condition-ver-status"
SNOMED = "http://snomed.info/sct"
ACT = "http://terminology.hl7.org/CodeSystem/v3-ActCode"
ADJ = "http://terminology.hl7.org/CodeSystem/adjudication"
C4BB_ADJ = "http://hl7.org/fhir/us/carin-bb/CodeSystem/C4BBAdjudication"
CHEMO = (SNOMED, "367336001")
CYCLE_DAYS = 21


def _d(today: date, days_ago: int) -> str:
    return (today - timedelta(days=days_ago)).isoformat()


def _subject() -> dict:
    return {"reference": f"Patient/{PATIENT_ID}"}


def _condition(rid: str, code: str, onset: str) -> dict:
    return {
        "resourceType": "Condition", "id": rid, "subject": _subject(), "onsetDateTime": onset,
        "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-category",
                                  "code": "problem-list-item"}]}],
        "code": {"coding": [{"system": ICD10, "code": code}]},
        "clinicalStatus": {"coding": [{"system": CLINICAL, "code": "active"}]},
        "verificationStatus": {"coding": [{"system": VERIFICATION, "code": "confirmed"}]},
    }


# Key dates, in days before today. Kept in one place so the story reads top to bottom.
SLEEP_STUDY = 150      # home sleep study: AHI 24 events/hour
SLEEP_CLINIC = 140     # in-person visit with the sleep physician
PRIOR_AUTH = 135       # the clinic prepares the CPAP prior-auth request
CANCER_DX = 80         # breast cancer confirmed
CYCLE_STARTS = (51, 30, 9)  # AC chemotherapy cycles 1-3; today is day 10 of cycle 3


def history(today: date) -> list[dict]:
    """Everything in Maya's record before today."""
    res: list[dict] = [
        {"resourceType": "Patient", "id": PATIENT_ID, "birthDate": "1968-03-14", "gender": "female",
         "name": [{"family": "Rao", "given": ["Maya"]}],
         "identifier": [{"system": "https://github.com/pushkarc20/care-journey/mrn", "value": "SYN-MAYA-0001"}]},
        {"resourceType": "Coverage", "id": "maya-coverage", "status": "active", "beneficiary": _subject(),
         "payor": [{"identifier": {"system": "https://github.com/pushkarc20/pa-requirements-checker/payer-id",
                                   "value": "SHP"}, "display": "Synthetic Health Plan"}],
         "period": {"start": _d(today, 400), "end": _d(today, -200)}},
        _condition("maya-osa", "G47.33", _d(today, SLEEP_STUDY)),
        {"resourceType": "Observation", "id": "maya-ahi", "status": "final", "subject": _subject(),
         "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category",
                                   "code": "procedure"}]}],
         "code": {"coding": [{"system": "http://loinc.org", "code": "90563-8"}]},
         "effectiveDateTime": _d(today, SLEEP_STUDY) + "T22:30:00Z",
         "valueQuantity": {"value": 24.0, "unit": "events/h", "system": "http://unitsofmeasure.org", "code": "/h"}},
        {"resourceType": "Encounter", "id": "maya-sleep-visit", "status": "finished", "subject": _subject(),
         "class": {"system": ACT, "code": "AMB"}, "period": {"start": _d(today, SLEEP_CLINIC) + "T09:30:00Z"}},
        _condition("maya-breast-cancer", "C50.911", _d(today, CANCER_DX)),
    ]
    for n, ago in enumerate(CYCLE_STARTS, start=1):
        res.append({
            "resourceType": "CarePlan", "id": f"maya-ac-cycle-{n}", "intent": "plan", "subject": _subject(),
            "status": "active" if n == len(CYCLE_STARTS) else "completed",
            "title": f"AC chemotherapy, cycle {n}",
            "category": [{"coding": [{"system": CHEMO[0], "code": CHEMO[1]}]}],
            "period": {"start": _d(today, ago), "end": _d(today, ago - CYCLE_DAYS + 1)},
        })
    return res


def _money(v: float) -> dict:
    return {"value": v, "currency": "USD"}


def _adj(system: str, code: str, v: float) -> dict:
    return {"category": {"coding": [{"system": system, "code": code}]}, "amount": _money(v)}


def er_visit(today: date) -> list[dict]:
    """Today's emergency visit, and the plan's EOB for it.

    Two blood cultures on one day is standard practice for a suspected
    neutropenic fever. The EOB Explainer flags any repeated code as a question
    to ask, never as an error, which is exactly what it should do here.
    """
    day = _d(today, 0)
    lines = [  # CPT code, billed, allowed
        ("99284", 950.00, 600.00),
        ("85025", 80.00, 35.00),
        ("87040", 120.00, 45.00),
        ("87040", 120.00, 45.00),
    ]
    items, totals = [], {"submitted": 0.0, "eligible": 0.0, "coinsurance": 0.0, "benefit": 0.0}
    for seq, (cpt, billed, allowed) in enumerate(lines, start=1):
        coins = round(allowed * 0.2, 2)
        paid = round(allowed - coins, 2)
        for k, v in (("submitted", billed), ("eligible", allowed), ("coinsurance", coins), ("benefit", paid)):
            totals[k] = round(totals[k] + v, 2)
        items.append({
            "sequence": seq,
            "productOrService": {"coding": [{"system": "http://www.ama-assn.org/go/cpt", "code": cpt}]},
            "servicedDate": day,
            "adjudication": [_adj(ADJ, "submitted", billed), _adj(ADJ, "eligible", allowed),
                             _adj(ADJ, "deductible", 0.0), _adj(C4BB_ADJ, "coinsurance", coins),
                             _adj(ADJ, "benefit", paid)],
        })
    eob = {
        "resourceType": "ExplanationOfBenefit", "id": "maya-er-eob",
        "meta": {"profile": ["http://hl7.org/fhir/us/carin-bb/StructureDefinition/"
                             "C4BB-ExplanationOfBenefit-Professional-NonClinician|2.2.1"]},
        "identifier": [{"type": {"coding": [{"system": "http://hl7.org/fhir/us/carin-bb/CodeSystem/C4BBIdentifierType",
                                             "code": "uc"}]},
                        "system": "https://github.com/pushkarc20/care-journey/claim", "value": "SYN-MAYA-ER-0001"}],
        "status": "active", "use": "claim", "outcome": "complete",
        "type": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/claim-type", "code": "professional"}]},
        "patient": _subject(),
        "billablePeriod": {"start": day, "end": day},
        "created": day,
        "insurer": {"display": "Synthetic Health Plan"},
        "provider": {"display": "Synthetic Emergency Physicians"},
        "insurance": [{"focal": True, "coverage": {"reference": "Coverage/maya-coverage"}}],
        "item": items,
        "total": [_adj(ADJ, "submitted", totals["submitted"]), _adj(ADJ, "eligible", totals["eligible"]),
                  _adj(ADJ, "deductible", 0.0), _adj(C4BB_ADJ, "coinsurance", totals["coinsurance"]),
                  _adj(ADJ, "benefit", totals["benefit"]),
                  _adj(C4BB_ADJ, "memberliability", totals["coinsurance"])],
    }
    encounter = {"resourceType": "Encounter", "id": "maya-er-visit", "status": "finished", "subject": _subject(),
                 "class": {"system": ACT, "code": "EMER"},
                 "reasonCode": [{"coding": [{"system": ICD10, "code": "R50.9"}]}],
                 "period": {"start": day + "T11:40:00Z", "end": day + "T16:10:00Z"}}
    return [encounter, eob]


def bundle(resources: list[dict]) -> dict:
    """A collection Bundle with the synthetic-data tag, as the downstream apps expect."""
    return {"resourceType": "Bundle", "type": "collection", "meta": {"tag": [dict(SYNTHETIC_TAG)]},
            "entry": [{"fullUrl": f"{r['resourceType']}/{r['id']}", "resource": r} for r in resources]}


def prior_auth_date(today: date) -> date:
    return today - timedelta(days=PRIOR_AUTH)
