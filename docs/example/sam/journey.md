# Sam's care journey

Run on 2026-12-19. Record held in: FHIR server at http://localhost:8080/fhir. Sam is fictional; so is every value below.

## 1. Prior authorization for CPAP, before the sleep study

Prior-auth checker, SHP-PA-CPAP-001 v0.1.1, as of 2026-08-06. **2 items need attention before this request is submitted.**

| Item | Status | Requirement |
|---|---|---|
| C1 | Met | Active coverage with Synthetic Health Plan on the as-of date. |
| C2 | Met | An active, confirmed diagnosis of obstructive sleep apnea (ICD-10-CM G47.33). |
| C3 | Missing | An obstructive apnea-hypopnea index of at least 15 events per hour from a diagnostic sleep study in the past 365 days. |
| C4 | Met | An in-person ambulatory evaluation in the past 180 days. |
| C5 | Met | The patient is 18 or older on the as-of date. |
| C6 | Attestation required | Clinician attestation that CPAP instruction was given and a follow-up visit to assess benefit is planned. |

Written back to the record: `QuestionnaireResponse/sam-cpap-prior-auth`.

## 2. A fever on radiotherapy, day 19

CareSignal imported Sam O., 65, Head and neck cancer, Radiotherapy to the larynx, 6 weeks, from the record. Today is day 19 of treatment, taken from the CarePlan, not from Sam.

Sam checked in from home. Graded **AMBER** by rules v1.0.0:

- Fever 38.2 °C during radiotherapy

A nurse must call by 2026-12-19T23:02:50+00:00. Written back to the record: `QuestionnaireResponse/caresignal-qr-17`, `Task/caresignal-task-17`.

## 3. The bill for the urgent-care visit

The urgent-care visit and `ExplanationOfBenefit/sam-eob` (3 lines) were added to the record. The EOB Explainer read the EOB from the record and explained it in its built-in mode, so nothing left the machine:

```
WHAT HAPPENED
This is a summary of one professional claim with 3 line items. The provider listed is Synthetic Urgent Care. In short: the plan reports a payment of $40.00, and the EOB says you owe $350.00.

THE MONEY
  Billed by the provider: $530.00
      The amount the provider charged.
  Allowed amount: $390.00
      The amount the plan treats as eligible for payment.
  Paid by your plan: $40.00
      The payment the plan reports.
  Your responsibility: $350.00
      The amount the plan reports as your responsibility.

WORTH ASKING ABOUT
  - The insurer marked $190.00 as not covered. This appears on line item(s) 3.
      Question to ask: Can you tell me why this amount was marked as not covered, and whether I can ask for it to be reviewed?
  - Excluding the $190.00 marked as not covered, your responsibility is $160.00, about 80% of the $200.00 allowed amount. The EOB itemizes $150.00 deductible, $10.00 coinsurance.
      Question to ask: Can you confirm how much of my deductible and out-of-pocket limit has been used so far?

NEXT STEPS
If anything is unclear, contact your insurer or the provider's billing office and ask about the items above.

This explanation was generated from the data in your EOB. It is not medical, legal, or billing advice, and it does not say whether any bill is accurate. For questions about your bill, contact your insurer or the provider's billing office.
```

## Who wrote what to the record, and when

Built from the final record alone: each resource's own date and its `meta.source`.

| Date | Day | What | Written by |
|---|---|---|---|
| 2025-11-14 | -400 | Coverage with Synthetic Health Plan starts | Clinic EHR (synthetic history) |
| 2026-08-01 | -140 | Diagnosis recorded: ICD-10-CM G47.33 | Clinic EHR (synthetic history) |
| 2026-08-01 | -140 | Clinic visit | Clinic EHR (synthetic history) |
| 2026-08-06 | -135 | Prior-auth questionnaire pre-filled from the record | Prior-auth checker |
| 2026-09-30 | -80 | Diagnosis recorded: ICD-10-CM C32.9 | Clinic EHR (synthetic history) |
| 2026-12-01 | -18 | Radiotherapy to the larynx, 6 weeks starts (active) | Clinic EHR (synthetic history) |
| 2026-12-19 | today | Symptom check-in, graded AMBER | CareSignal |
| 2026-12-19 | today | Nurse call-back task, priority urgent | CareSignal |
| 2026-12-19 | today | Same-day visit for fever (R50.9) | Clinic EHR (synthetic history) |
| 2026-12-19 | today | Plan's EOB: 3 lines, $350.00 owed | Health plan (synthetic claim) |

## The shared record at the end

| Resource | Count |
|---|---|
| CarePlan | 1 |
| Condition | 2 |
| Coverage | 1 |
| Encounter | 2 |
| ExplanationOfBenefit | 1 |
| Patient | 1 |
| QuestionnaireResponse | 2 |
| Task | 1 |

| Written by | Resources |
|---|---|
| Clinic EHR (synthetic history) | 7 |
| CareSignal | 2 |
| Prior-auth checker | 1 |
| Health plan (synthetic claim) | 1 |
