# care-journey

![CI](https://github.com/pushkarc20/care-journey/actions/workflows/ci.yml/badge.svg)

**Two fictional patients, one shared FHIR record each, three separate healthcare apps.** Maya has sleep apnoea and breast cancer. Over five months she needs a CPAP device approved, reports a fever on chemotherapy day 10, ends up in the emergency room, and gets a bill she doesn't understand. Each of those moments is handled by a different app I built. Here they all read from and write to the same record on a FHIR server, the way they would in a real health system. A second patient, Sam, goes through the same apps and takes a different path at every step, because his record is different.

![Maya's journey report: prior-auth check, red fever triage, EOB explanation](docs/journey.png)

> **Synthetic data only.** Maya, Sam, their plan, her providers and every value are invented. Not medical, billing or legal advice. A personal portfolio project, not affiliated with any employer, health system, payer or standards body.

## The journey

```mermaid
sequenceDiagram
    autonumber
    participant R as Shared record<br/>(HAPI FHIR)
    participant PA as Prior-auth checker
    participant CS as CareSignal
    participant EOB as EOB Explainer
    Note over R: Maya's history: coverage, sleep study,<br/>breast cancer, three chemo cycles
    R->>PA: Bundle (Patient, Coverage, Condition, Observation, Encounter)
    PA->>R: QuestionnaireResponse: CPAP request pre-filled, 1 item needs a clinician
    R->>CS: Bundle (Patient, cancer Condition, chemo CarePlan)
    Note over CS: Fever 38.4 °C on cycle day 10:<br/>RED, possible neutropenic fever
    CS->>R: QuestionnaireResponse (her check-in) + Task (stat, call within 1 h)
    Note over R: Emergency visit and the plan's EOB are added
    R->>EOB: ExplanationOfBenefit (CARIN Blue Button)
    Note over EOB: $145 owed, and two blood cultures<br/>flagged as a question, not an error
```

| Moment | App | Reads from the record | Writes back | What it shows |
|---|---|---|---|---|
| 5 months ago: getting her CPAP approved | [pa-requirements-checker](https://github.com/pushkarc20/pa-requirements-checker) | Patient, Coverage, Condition (G47.33), Observation (AHI, LOINC 90563-8), Encounter | QuestionnaireResponse, pre-filled in the style of Da Vinci DTR | 5 of 6 documentation items met from the record; the sixth needs a clinician's attestation, which the tool never answers itself |
| Today: a fever on chemotherapy | [caresignal](https://github.com/pushkarc20/caresignal) | Patient, cancer Condition (C50.911), chemotherapy CarePlan (cycle start) | QuestionnaireResponse (the check-in) and Task (priority `stat`, deadline, reasons) | The same 38.4 °C is red because the record says she's on day 10 of an AC cycle, inside the nadir window |
| Later: the bill for the emergency visit | [eob-explainer](https://github.com/pushkarc20/eob-explainer) | ExplanationOfBenefit | Nothing (it is a patient-side reader) | Plain-language totals, and a repeated blood-culture code raised as a question to ask. Two cultures are standard for a suspected neutropenic fever, which is why the tool asks and never accuses |

CareSignal also escalates a red report nobody has picked up: to the charge nurse after 30 minutes, then the on-call oncologist. When that happens, the Task in the record says so.

## A second patient, a different path

Sam Okafor has sleep apnoea and cancer of the larynx. Nothing in the code changes for him. His record does, and each app reacts to what it reads.

| Step | Maya Rao | Sam Okafor | Why they differ |
|---|---|---|---|
| Prior auth | 1 item needs attention (the clinician's attestation) | 2 items need attention: the attestation, and the sleep study is missing | Sam has seen the sleep physician, but his home sleep study isn't in the record yet. The checker reports a gap and does not guess |
| Triage | RED: fever 38.4 °C on chemo day 10, possible neutropenic fever | AMBER: fever 38.2 °C during radiotherapy | His CarePlan is radiotherapy, not chemotherapy, so CareSignal's rules call for same-day review, not a call within the hour |
| Claim | Emergency visit, 20% coinsurance: $145 owed. Two blood cultures raised as a question | Same-day urgent care: $350 owed. $150 deductible, and a $190 chest X-ray the plan didn't cover | The EOB Explainer asks why a line wasn't covered and whether it can be reviewed, and asks about the deductible |

![The two journeys side by side](docs/journeys.png)

Reports from a real run against HAPI FHIR: [both patients side by side](docs/example/index.md), [Maya's journey](docs/example/maya/journey.md) and [record](docs/example/maya/record.json), [Sam's journey](docs/example/sam/journey.md) and [record](docs/example/sam/record.json).

## Who wrote what to the record, and when

Every write carries `meta.source`, naming the app that made it. Each report ends with a timeline built from the final record alone: every resource in date order with its writer. It shows what the FHIR server actually holds, not what the runner meant to write. Here is Maya's:

| Day | What | Written by |
|---|---|---|
| -150 | Sleep study: AHI 24 events/h | Clinic EHR (synthetic history) |
| -135 | Prior-auth questionnaire pre-filled from the record | Prior-auth checker |
| -9 | AC chemotherapy, cycle 3 starts (active) | Clinic EHR (synthetic history) |
| today | Symptom check-in, graded RED | CareSignal |
| today | Nurse call-back task, priority stat | CareSignal |
| today | Emergency visit for fever (R50.9) | Clinic EHR (synthetic history) |
| today | Plan's EOB: 4 lines, $145.00 owed | Health plan (synthetic claim) |

In a real health system this is the audit question that comes up first: which system put this in the patient's record? HAPI keeps `meta.source` only when told to, so the compose file sets `hapi.fhir.store_meta_source_information`. If a server drops it, the timeline says "unknown" rather than guessing.

## Why I built it

Each app answers one person's question: a prior-auth coordinator ("what's missing before I submit?"), an oncology nurse ("who do I call first?"), and a patient ("what do I owe, and is anything worth asking about?"). They're useful alone, but most of the value and most of the difficulty in healthcare software is between systems. Connecting them showed me where:

- **Context has to come from the record, not the user.** CareSignal grades the fever red only because the CarePlan says cycle day 10. Asking Maya for her cycle day would be a patient-safety risk.
- **Every app needs a different slice of the same patient.** The prior-auth checker's allow-list parser reads five resource types and ignores the rest, including her cancer and her symptom reports. Minimum-necessary access is a design choice, not a filter added later.
- **Writing back is the hard part.** Reading a record is easy. Deciding what an app is allowed to add to it (a pre-filled questionnaire, a nurse task, nothing at all) is where the product decisions are.
- **The safety rules travel with each app.** The prior-auth checker still refuses untagged data and leaves the attestation to a clinician. CareSignal still versions its triage rules. The EOB Explainer still runs locally by default. Connecting them weakened none of that.

## Run it

### With Docker: one command

```bash
git clone https://github.com/pushkarc20/care-journey.git
cd care-journey
docker compose up --build
```

This starts HAPI FHIR on port 8080 and CareSignal on port 8000, and builds a runner holding the prior-auth checker and the EOB Explainer, each at a pinned commit in its own virtual environment. The runner plays both journeys, then exits. The first build takes a few minutes.

Then:
- Open `out/index.html` to compare the two patients, then `out/maya/journey.html` and `out/sam/journey.html` for each journey.
- Open http://localhost:8000. Maya is in CareSignal's nurse queue, red, at the top, and Sam is amber.
- Browse the records at http://localhost:8080/fhir/Patient/maya-rao/$everything and http://localhost:8080/fhir/Patient/sam-okafor/$everything.

Run the journey again with `make journey`. Stop everything with `make down`.

### Without Docker

Use your existing clones and their `.venv` folders. First `git pull` in each of the three, because the journey needs CareSignal's FHIR endpoints and the prior-auth checker's `check_bundle.py`. Start CareSignal (`uvicorn app.main:app` in its folder), then:

```bash
make local PROJECTS=~/projects
```

Without `--fhir` the record is kept in memory. Add `--patient maya` or `--patient sam` to run one patient. To use a FHIR server, add `--fhir http://localhost:8080/fhir` to the command in the Makefile.

## How it's built

```
journey/record.py    Maya's and Sam's records as FHIR R4, every date relative to today
journey/store.py     the record on a FHIR server (transaction in, Patient/$everything out) or in memory;
                     every write stamped with meta.source
journey/run.py       the four steps per patient; each app runs as itself (HTTP API or its own CLI and venv)
journey/timeline.py  who wrote what and when, read back from the final record
journey/report.py    Markdown and HTML reports, and the side-by-side comparison
docker-compose.yml  HAPI FHIR, CareSignal and the runner, each pinned
tests/              record and report checks; the CI "journey" job runs the whole stack
```

- **Nothing is re-implemented here.** The runner calls CareSignal's API and the other two apps' own command-line scripts. If an app changes, the journey tests that change.
- **Each app is pinned to a commit.** The compose file names the exact commit of each repository, so a run today is repeatable later.
- **Dates move with the calendar.** The record is generated relative to today, so the CPAP look-back windows and the chemotherapy cycle day always line up.
- **Standard library only** for the runner, so it runs with any Python 3.10+.
- **CI runs the real stack.** The `journey` job starts HAPI, CareSignal and the runner with Docker Compose and checks both outcomes. For Maya: one prior-auth item needs attention, the fever is red, and the blood-culture question is raised. For Sam: the sleep study is missing, the fever is amber, and the uncovered line is raised. For both, the Task is in the record and every resource came back from HAPI with the app that wrote it.

To make the apps connect, two of them gained small entry points: CareSignal's `POST /api/fhir/import` and `GET /api/reports/{id}/fhir`, and the prior-auth checker's `scripts/check_bundle.py`. The EOB Explainer needed no change.

## Limitations

- Two patients, one path each. Running the journey again adds another check-in to each record.
- No authentication or SMART on FHIR. Every app talks to an open local FHIR server.
- The FHIR mapping is deliberately small (no mCODE, no US Core validation), and HAPI stores whatever it's given.
- US payer concepts (prior auth, EOBs) sit next to oncology triage that would be used in many countries. That's a portfolio choice, not a claim that one product would do all three.
