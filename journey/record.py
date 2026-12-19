"""The patients' records: two fictional patients, written as FHIR R4.

Every date is relative to `today`, so each story always ends today and the apps'
date windows (cycle day, look-back periods) line up whenever it is run.

Each record is in two parts:
- history(): everything before today (coverage, sleep apnoea work-up, cancer
  diagnosis, treatment plan).
- visit(): what today's check-in leads to (a visit and, later, the plan's
  Explanation of Benefit for it).

The two patients start from the same kind of record and branch at every step:

| Step       | Maya Rao                         | Sam Okafor                              |
|------------|----------------------------------|-----------------------------------------|
| Prior auth | sleep study on file: 1 item left | no sleep study yet: 2 items left        |
| Triage     | fever on chemo day 10: RED       | fever on radiotherapy: AMBER            |
| Claim      | emergency visit, 20% coinsurance | urgent care, deductible and a line the  |
|            |                                  | plan did not cover                      |

All names, identifiers, amounts and dates are invented. Codes are public
code-system identifiers only (ICD-10-CM, LOINC, SNOMED CT, CPT codes without
descriptions).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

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
CHEMO = "367336001"
RADIOTHERAPY = "108290001"


@dataclass(frozen=True)
class Line:
    """One EOB line. `covered=False` means the plan paid nothing and the whole allowed amount is not covered."""
    cpt: str
    billed: float
    allowed: float
    covered: bool = True


@dataclass(frozen=True)
class Persona:
    key: str                  # short id prefix, such as "maya"
    given: str
    family: str
    birth: str
    gender: str
    mrn: str
    cancer_code: str          # ICD-10-CM
    treatment: str            # CHEMO or RADIOTHERAPY
    plan_title: str
    plan_starts: tuple[int, ...]   # days before today; the last one is the active plan
    plan_days: int
    check_in: dict            # what the patient reports to CareSignal today
    visit_class: str          # AMB or EMER
    visit_hours: tuple[str, str]
    lines: tuple[Line, ...]
    deductible_left: float    # how much of the deductible is still to meet before this claim
    coinsurance: float
    claim_value: str
    sleep_study: int | None   # days before today; None means no sleep study in the record yet
    sleep_clinic: int = 140
    prior_auth: int = 135
    cancer_dx: int = 80
    story: dict = field(default_factory=dict)  # short phrases the report uses

    @property
    def patient_id(self) -> str:
        return f"{self.key}-{self.family.lower()}"

    @property
    def name(self) -> str:
        return f"{self.given} {self.family}"


MAYA = Persona(
    key="maya", given="Maya", family="Rao", birth="1968-03-14", gender="female", mrn="SYN-MAYA-0001",
    cancer_code="C50.911", treatment=CHEMO, plan_title="AC chemotherapy, cycle {n}",
    plan_starts=(51, 30, 9), plan_days=21,  # cycles 1-3; today is day 10 of cycle 3
    check_in={"fever": 38.4, "fatigue": 1},  # 38.4 °C, and tiredness that limits her day
    visit_class="EMER", visit_hours=("11:40", "16:10"),
    # Two blood cultures on one day is standard practice for a suspected neutropenic
    # fever. The EOB Explainer flags any repeated code as a question to ask, never as
    # an error, which is exactly what it should do here.
    lines=(Line("99284", 950.00, 600.00), Line("85025", 80.00, 35.00),
           Line("87040", 120.00, 45.00), Line("87040", 120.00, 45.00)),
    deductible_left=0.0, coinsurance=0.2, claim_value="SYN-MAYA-ER-0001",
    sleep_study=150,
    story={"treatment": "chemotherapy", "visit": "emergency visit", "pa": "Prior authorization for her CPAP"},
)

SAM = Persona(
    key="sam", given="Sam", family="Okafor", birth="1961-09-02", gender="male", mrn="SYN-SAM-0002",
    cancer_code="C32.9", treatment=RADIOTHERAPY, plan_title="Radiotherapy to the larynx, 6 weeks",
    plan_starts=(18,), plan_days=42,  # today is day 19 of radiotherapy
    check_in={"fever": 38.2},
    visit_class="AMB", visit_hours=("15:20", "16:05"),
    # Seen the same afternoon in urgent care, as an amber grade allows. The chest X-ray
    # was read by an out-of-network radiology group, so the plan did not cover it.
    lines=(Line("99214", 260.00, 165.00), Line("85025", 80.00, 35.00),
           Line("71046", 190.00, 190.00, covered=False)),
    deductible_left=150.0, coinsurance=0.2, claim_value="SYN-SAM-UC-0001",
    sleep_study=None,  # the sleep physician has seen him; the home sleep study is not done yet
    story={"treatment": "radiotherapy", "visit": "urgent-care visit", "pa": "Prior authorization for CPAP, before the sleep study"},
)

PERSONAS = {p.key: p for p in (MAYA, SAM)}

# Kept for the single-patient API the tests and older scripts use.
PATIENT_ID = MAYA.patient_id


def _d(today: date, days_ago: int) -> str:
    return (today - timedelta(days=days_ago)).isoformat()


def _subject(p: Persona) -> dict:
    return {"reference": f"Patient/{p.patient_id}"}


def _condition(p: Persona, rid: str, code: str, onset: str) -> dict:
    return {
        "resourceType": "Condition", "id": rid, "subject": _subject(p), "onsetDateTime": onset,
        "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-category",
                                  "code": "problem-list-item"}]}],
        "code": {"coding": [{"system": ICD10, "code": code}]},
        "clinicalStatus": {"coding": [{"system": CLINICAL, "code": "active"}]},
        "verificationStatus": {"coding": [{"system": VERIFICATION, "code": "confirmed"}]},
    }


def history(today: date, p: Persona = MAYA) -> list[dict]:
    """Everything in the patient's record before today."""
    k = p.key
    res: list[dict] = [
        {"resourceType": "Patient", "id": p.patient_id, "birthDate": p.birth, "gender": p.gender,
         "name": [{"family": p.family, "given": [p.given]}],
         "identifier": [{"system": "https://github.com/pushkarc20/care-journey/mrn", "value": p.mrn}]},
        {"resourceType": "Coverage", "id": f"{k}-coverage", "status": "active", "beneficiary": _subject(p),
         "payor": [{"identifier": {"system": "https://github.com/pushkarc20/pa-requirements-checker/payer-id",
                                   "value": "SHP"}, "display": "Synthetic Health Plan"}],
         "period": {"start": _d(today, 400), "end": _d(today, -200)}},
        _condition(p, f"{k}-osa", "G47.33", _d(today, p.sleep_study or p.sleep_clinic)),
    ]
    if p.sleep_study is not None:
        res.append(
            {"resourceType": "Observation", "id": f"{k}-ahi", "status": "final", "subject": _subject(p),
             "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category",
                                       "code": "procedure"}]}],
             "code": {"coding": [{"system": "http://loinc.org", "code": "90563-8"}]},
             "effectiveDateTime": _d(today, p.sleep_study) + "T22:30:00Z",
             "valueQuantity": {"value": 24.0, "unit": "events/h", "system": "http://unitsofmeasure.org",
                               "code": "/h"}})
    res += [
        {"resourceType": "Encounter", "id": f"{k}-sleep-visit", "status": "finished", "subject": _subject(p),
         "class": {"system": ACT, "code": "AMB"}, "period": {"start": _d(today, p.sleep_clinic) + "T09:30:00Z"}},
        _condition(p, f"{k}-cancer", p.cancer_code, _d(today, p.cancer_dx)),
    ]
    for n, ago in enumerate(p.plan_starts, start=1):
        last = n == len(p.plan_starts)
        res.append({
            "resourceType": "CarePlan", "id": f"{k}-plan-{n}", "intent": "plan", "subject": _subject(p),
            "status": "active" if last else "completed",
            "title": p.plan_title.format(n=n),
            "category": [{"coding": [{"system": SNOMED, "code": p.treatment}]}],
            "period": {"start": _d(today, ago), "end": _d(today, ago - p.plan_days + 1)},
        })
    return res


def _money(v: float) -> dict:
    return {"value": v, "currency": "USD"}


def _adj(system: str, code: str, v: float) -> dict:
    return {"category": {"coding": [{"system": system, "code": code}]}, "amount": _money(v)}


def adjudicate(p: Persona) -> list[dict]:
    """Split each line into deductible, coinsurance, not covered and plan payment."""
    left, out = p.deductible_left, []
    for ln in p.lines:
        a = {"submitted": ln.billed, "eligible": ln.allowed, "deductible": 0.0, "coinsurance": 0.0,
             "noncovered": 0.0, "benefit": 0.0}
        if not ln.covered:
            a["noncovered"] = ln.allowed
        else:
            ded = round(min(left, ln.allowed), 2)
            left = round(left - ded, 2)
            coins = round((ln.allowed - ded) * p.coinsurance, 2)
            a.update(deductible=ded, coinsurance=coins, benefit=round(ln.allowed - ded - coins, 2))
        out.append(a)
    return out


ADJ_SYSTEM = {"submitted": ADJ, "eligible": ADJ, "deductible": ADJ, "benefit": ADJ,
              "coinsurance": C4BB_ADJ, "noncovered": C4BB_ADJ, "memberliability": C4BB_ADJ}


def visit(today: date, p: Persona = MAYA) -> list[dict]:
    """Today's visit, and the plan's EOB for it."""
    day, k = _d(today, 0), p.key
    split = adjudicate(p)
    items, totals = [], dict.fromkeys(split[0], 0.0)
    for seq, (ln, a) in enumerate(zip(p.lines, split), start=1):
        for c, v in a.items():
            totals[c] = round(totals[c] + v, 2)
        cats = [c for c in a if c != "noncovered" or a[c]]
        items.append({
            "sequence": seq,
            "productOrService": {"coding": [{"system": "http://www.ama-assn.org/go/cpt", "code": ln.cpt}]},
            "servicedDate": day,
            "adjudication": [_adj(ADJ_SYSTEM[c], c, a[c]) for c in cats],
        })
    totals["memberliability"] = round(totals["deductible"] + totals["coinsurance"] + totals["noncovered"], 2)
    cats = [c for c in totals if c != "noncovered" or totals[c]]
    eob = {
        "resourceType": "ExplanationOfBenefit", "id": f"{k}-eob",
        "meta": {"profile": ["http://hl7.org/fhir/us/carin-bb/StructureDefinition/"
                             "C4BB-ExplanationOfBenefit-Professional-NonClinician|2.2.1"]},
        "identifier": [{"type": {"coding": [{"system": "http://hl7.org/fhir/us/carin-bb/CodeSystem/C4BBIdentifierType",
                                             "code": "uc"}]},
                        "system": "https://github.com/pushkarc20/care-journey/claim", "value": p.claim_value}],
        "status": "active", "use": "claim", "outcome": "complete",
        "type": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/claim-type", "code": "professional"}]},
        "patient": _subject(p),
        "billablePeriod": {"start": day, "end": day},
        "created": day,
        "insurer": {"display": "Synthetic Health Plan"},
        "provider": {"display": "Synthetic Emergency Physicians" if p.visit_class == "EMER"
                     else "Synthetic Urgent Care"},
        "insurance": [{"focal": True, "coverage": {"reference": f"Coverage/{k}-coverage"}}],
        "item": items,
        "total": [_adj(ADJ_SYSTEM[c], c, totals[c]) for c in cats],
    }
    encounter = {"resourceType": "Encounter", "id": f"{k}-visit", "status": "finished", "subject": _subject(p),
                 "class": {"system": ACT, "code": p.visit_class},
                 "reasonCode": [{"coding": [{"system": ICD10, "code": "R50.9"}]}],
                 "period": {"start": f"{day}T{p.visit_hours[0]}:00Z", "end": f"{day}T{p.visit_hours[1]}:00Z"}}
    return [encounter, eob]


def er_visit(today: date) -> list[dict]:
    """Maya's emergency visit (the original single-patient name)."""
    return visit(today, MAYA)


def bundle(resources: list[dict]) -> dict:
    """A collection Bundle with the synthetic-data tag, as the downstream apps expect."""
    return {"resourceType": "Bundle", "type": "collection", "meta": {"tag": [dict(SYNTHETIC_TAG)]},
            "entry": [{"fullUrl": f"{r['resourceType']}/{r['id']}", "resource": r} for r in resources]}


def prior_auth_date(today: date, p: Persona = MAYA) -> date:
    return today - timedelta(days=p.prior_auth)
