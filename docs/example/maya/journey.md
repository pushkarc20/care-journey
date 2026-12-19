# Maya's care journey

Run on 2026-12-19. Record held in: FHIR server at http://localhost:8080/fhir. Maya is fictional; so is every value below.

## 1. Prior authorization for her CPAP

Prior-auth checker, SHP-PA-CPAP-001 v0.1.1, as of 2026-08-06. **1 item needs attention before this request is submitted.**

| Item | Status | Requirement |
|---|---|---|
| C1 | Met | Active coverage with Synthetic Health Plan on the as-of date. |
| C2 | Met | An active, confirmed diagnosis of obstructive sleep apnea (ICD-10-CM G47.33). |
| C3 | Met | An obstructive apnea-hypopnea index of at least 15 events per hour from a diagnostic sleep study in the past 365 days. |
| C4 | Met | An in-person ambulatory evaluation in the past 180 days. |
| C5 | Met | The patient is 18 or older on the as-of date. |
| C6 | Attestation required | Clinician attestation that CPAP instruction was given and a follow-up visit to assess benefit is planned. |

Written back to the record: `QuestionnaireResponse/maya-cpap-prior-auth`.

## 2. A fever on chemotherapy, day 10

CareSignal imported Maya R., 58, Breast cancer, AC chemotherapy, cycle 3, from the record. Today is day 10 of treatment, taken from the CarePlan, not from Maya.

Maya checked in from home. Graded **RED** by rules v1.0.0:

- Fever 38.4 °C on chemo day 10: possible neutropenic fever
- Tiredness: It limits my daily activities

A nurse must call by 2026-12-19T16:02:48+00:00. Written back to the record: `QuestionnaireResponse/caresignal-qr-16`, `Task/caresignal-task-16`.

## 3. The bill for the emergency visit

The emergency visit and `ExplanationOfBenefit/maya-eob` (4 lines) were added to the record. The EOB Explainer read the EOB from the record and explained it in its built-in mode, so nothing left the machine:

```
WHAT HAPPENED
This is a summary of one professional claim with 4 line items. The provider listed is Synthetic Emergency Physicians. In short: the plan reports a payment of $580.00, and the EOB says you owe $145.00.

THE MONEY
  Billed by the provider: $1,270.00
      The amount the provider charged.
  Allowed amount: $725.00
      The amount the plan treats as eligible for payment.
  Paid by your plan: $580.00
      The payment the plan reports.
  Your responsibility: $145.00
      The amount the plan reports as your responsibility.

WORTH ASKING ABOUT
  - Service code 87040 on Dec 19, 2026 appears 2 times at $120.00 each, after any reversals are netted out (line items 3, 4).
      Question to ask: Can you tell me whether these were separate services or a repeated entry, and how each line was processed?

NEXT STEPS
If anything is unclear, contact your insurer or the provider's billing office and ask about the items above.

This explanation was generated from the data in your EOB. It is not medical, legal, or billing advice, and it does not say whether any bill is accurate. For questions about your bill, contact your insurer or the provider's billing office.
```

## Who wrote what to the record, and when

Built from the final record alone: each resource's own date and its `meta.source`.

| Date | Day | What | Written by |
|---|---|---|---|
| 2025-11-14 | -400 | Coverage with Synthetic Health Plan starts | Clinic EHR (synthetic history) |
| 2026-07-22 | -150 | Diagnosis recorded: ICD-10-CM G47.33 | Clinic EHR (synthetic history) |
| 2026-07-22 | -150 | Sleep study: AHI 24 events/h | Clinic EHR (synthetic history) |
| 2026-08-01 | -140 | Clinic visit | Clinic EHR (synthetic history) |
| 2026-08-06 | -135 | Prior-auth questionnaire pre-filled from the record | Prior-auth checker |
| 2026-09-30 | -80 | Diagnosis recorded: ICD-10-CM C50.911 | Clinic EHR (synthetic history) |
| 2026-10-29 | -51 | AC chemotherapy, cycle 1 starts (completed) | Clinic EHR (synthetic history) |
| 2026-11-19 | -30 | AC chemotherapy, cycle 2 starts (completed) | Clinic EHR (synthetic history) |
| 2026-12-10 | -9 | AC chemotherapy, cycle 3 starts (active) | Clinic EHR (synthetic history) |
| 2026-12-19 | today | Symptom check-in, graded RED | CareSignal |
| 2026-12-19 | today | Nurse call-back task, priority stat | CareSignal |
| 2026-12-19 | today | Emergency visit for fever (R50.9) | Clinic EHR (synthetic history) |
| 2026-12-19 | today | Plan's EOB: 4 lines, $145.00 owed | Health plan (synthetic claim) |

## The shared record at the end

| Resource | Count |
|---|---|
| CarePlan | 3 |
| Condition | 2 |
| Coverage | 1 |
| Encounter | 2 |
| ExplanationOfBenefit | 1 |
| Observation | 1 |
| Patient | 1 |
| QuestionnaireResponse | 2 |
| Task | 1 |

| Written by | Resources |
|---|---|
| Clinic EHR (synthetic history) | 10 |
| CareSignal | 2 |
| Prior-auth checker | 1 |
| Health plan (synthetic claim) | 1 |
