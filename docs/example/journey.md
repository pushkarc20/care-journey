# Maya's care journey

Run on 2026-12-18. Record held in: FHIR server at http://localhost:8080/fhir. Maya is fictional; so is every value below.

## 1. Prior authorization for her CPAP

Prior-auth checker, SHP-PA-CPAP-001 v0.1.1, as of 2026-08-05. **1 item needs attention before this request is submitted.**

| Item | Status | Requirement |
|---|---|---|
| C1 | Met | Active coverage with Synthetic Health Plan on the as-of date. |
| C2 | Met | An active, confirmed diagnosis of obstructive sleep apnea (ICD-10-CM G47.33). |
| C3 | Met | An obstructive apnea-hypopnea index of at least 15 events per hour from a diagnostic sleep study in the past 365 days. |
| C4 | Met | An in-person ambulatory evaluation in the past 180 days. |
| C5 | Met | The patient is 18 or older on the as-of date. |
| C6 | Attestation required | Clinician attestation that CPAP instruction was given and a follow-up visit to assess benefit is planned. |

Written back to the record: `QuestionnaireResponse/maya-cpap-prior-auth`.

## 2. A fever on chemotherapy day 10

CareSignal imported Maya R., 58, Breast cancer, AC chemotherapy, cycle 3, from the record. Today is day 10 of the cycle, taken from the CarePlan, not from her.

She checked in from home. Graded **RED** by rules v1.0.0:

- Fever 38.4 °C on chemo day 10: possible neutropenic fever
- Tiredness: It limits my daily activities

A nurse must call by 2026-12-18T08:49:52+00:00. Written back to the record: `QuestionnaireResponse/caresignal-qr-7`, `Task/caresignal-task-7`.

## 3. The bill for the emergency visit

The emergency encounter and `ExplanationOfBenefit/maya-er-eob` (4 lines) were added to the record. The EOB Explainer read the EOB from the record and explained it in its built-in mode, so nothing left the machine:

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
  - Service code 87040 on Dec 18, 2026 appears 2 times at $120.00 each, after any reversals are netted out (line items 3, 4).
      Question to ask: Can you tell me whether these were separate services or a repeated entry, and how each line was processed?

NEXT STEPS
If anything is unclear, contact your insurer or the provider's billing office and ask about the items above.

This explanation was generated from the data in your EOB. It is not medical, legal, or billing advice, and it does not say whether any bill is accurate. For questions about your bill, contact your insurer or the provider's billing office.
```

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
