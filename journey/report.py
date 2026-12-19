"""Write the journey report as Markdown and as a single self-contained HTML page."""
from __future__ import annotations

import html as h
from pathlib import Path

STATUS = {"met": "Met", "not_met": "Not met", "missing": "Missing", "needs_review": "Needs review",
          "attestation_required": "Attestation required"}


def _status(s: str) -> str:
    return STATUS.get(s, s.replace("_", " ").capitalize())


LEVEL = {"red": "RED", "amber": "AMBER", "green": "GREEN"}


def _titles(r: dict) -> tuple[str, str, str, str]:
    pt, p, claim = r["patient"], r["triage"]["patient"], r["claim"]
    first = pt["given"]
    return (f"{first}'s care journey", pt["story"]["pa"],
            f"A fever on {pt['story']['treatment']}, day {p['cycle_day']}",
            f"The bill for the {claim['visit']}")


def markdown(r: dict) -> str:
    pa, tri, claim = r["prior_auth"], r["triage"], r["claim"]
    p, first = tri["patient"], r["patient"]["given"]
    title, t1, t2, t3 = _titles(r)
    lines = [
        f"# {title}",
        "",
        f"Run on {r['today']}. Record held in: {r['store']}. {first} is fictional; so is every value below.",
        "",
        f"## 1. {t1}",
        "",
        f"Prior-auth checker, {pa['policy']}, as of {pa['as_of']}. **{pa['headline']}**",
        "",
        "| Item | Status | Requirement |",
        "|---|---|---|",
        *[f"| {i['id']} | {_status(i['status'])} | {i['requirement']} |" for i in pa["items"]],
        "",
        f"Written back to the record: `{pa['written_back']}`.",
        "",
        f"## 2. {t2}",
        "",
        f"CareSignal imported {p['name']}, {p['age']}, {p['diagnosis']}, {p['plan']}, from the record. "
        f"Today is day {p['cycle_day']} of treatment, taken from the CarePlan, not from {first}.",
        "",
        f"{first} checked in from home. Graded **{LEVEL.get(tri['level'], tri['level'])}** "
        f"by rules v{tri['rules_version']}:",
        "",
        *[f"- {f}" for f in tri["findings"]],
        "",
        f"A nurse must call by {tri['respond_by']}. Written back to the record: "
        + ", ".join(f"`{w}`" for w in tri["written_back"]) + ".",
        "",
        f"## 3. {t3}",
        "",
        f"The {claim['visit']} and `{claim['eob']}` ({claim['lines']} lines) were added to the record. "
        "The EOB Explainer read the EOB from the record and explained it in its built-in mode, "
        "so nothing left the machine:",
        "",
        "```",
        claim["explanation"],
        "```",
        "",
        "## Who wrote what to the record, and when",
        "",
        "Built from the final record alone: each resource's own date and its `meta.source`.",
        "",
        "| Date | Day | What | Written by |",
        "|---|---|---|---|",
        *[f"| {t['date']} | {_day(t['day'])} | {t['what']} | {t['writer']} |" for t in r.get("timeline", [])],
        "",
        "## The shared record at the end",
        "",
        "| Resource | Count |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in r["record"].items()],
        "",
        "| Written by | Resources |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in r.get("writers", {}).items()],
        "",
    ]
    return "\n".join(lines)


def _day(n: int) -> str:
    return "today" if n == 0 else f"{n:+d}"


CSS = """
:root{color-scheme:light dark;--ink:light-dark(#151a30,#eef0f7);--mute:light-dark(#5a6078,#a7adc4);
--bg:light-dark(#fff,#0f1428);--card:light-dark(#f6f7fb,#171d38);--line:light-dark(#e3e5ee,#2a3150);
--red:#e5402f;--grn:#12857a;--amb:#d9730d;--hero:#1f2a5a}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
header{background:var(--hero);color:#fff;padding:40px max(5vw,16px)}
header p{color:#d6dbf2;max-width:70ch}
main{max-width:1000px;margin:0 auto;padding:24px max(5vw,16px) 60px}
h1{margin:0 0 8px;font-size:clamp(28px,4vw,40px)}h2{margin:36px 0 10px}
.step{background:var(--card);border-radius:16px;padding:18px 22px;margin:14px 0}
.app{font-size:13px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--mute)}
table{border-collapse:collapse;width:100%;font-size:15px}th,td{text-align:left;padding:8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:13px;color:var(--mute)}
.pill{display:inline-block;border-radius:99px;padding:2px 10px;font-weight:700;font-size:13px;color:#fff}
.red{background:var(--red)}.amber{background:var(--amb)}.green{background:var(--grn)}
.tl td:first-child{white-space:nowrap}.who{font-size:13px;font-weight:600;color:var(--mute)}
.cmp td,.cmp th{width:43%}.cmp td:first-child,.cmp th:first-child{width:14%}a{color:inherit}.met{color:var(--grn);font-weight:600}.att{color:var(--amb);font-weight:600}
pre{white-space:pre-wrap;background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:14px;font-size:14px}
code{font-size:14px}.wb{font-size:14px;color:var(--mute)}
"""


def page(r: dict) -> str:
    e = h.escape
    pa, tri, claim = r["prior_auth"], r["triage"], r["claim"]
    p, first = tri["patient"], r["patient"]["given"]
    title, t1, t2, t3 = _titles(r)
    rows = "".join(
        f"<tr><td>{e(i['id'])}</td><td class=\"{'met' if i['status'] == 'met' else 'att'}\">{e(_status(i['status']))}"
        f"</td><td>{e(i['requirement'])}</td></tr>" for i in pa["items"])
    counts = "".join(f"<tr><td>{e(k)}</td><td>{v}</td></tr>" for k, v in r["record"].items())
    by = "".join(f"<tr><td>{e(k)}</td><td>{v}</td></tr>" for k, v in r.get("writers", {}).items())
    tl = "".join(f"<tr><td>{e(t['date'])}</td><td>{e(_day(t['day']))}</td><td>{e(t['what'])}</td>"
                 f"<td class=\"who\">{e(t['writer'])}</td></tr>" for t in r.get("timeline", []))
    level = tri["level"] if tri["level"] in LEVEL else "red"
    wb = lambda xs: ", ".join(f"<code>{e(x)}</code>" for x in xs)  # noqa: E731
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(title)}</title>
<style>{CSS}</style></head><body>
<header><h1>{e(title)}</h1>
<p>One fictional patient, one shared FHIR record, three separate apps. Run on {e(r['today'])}. Record held in: {e(r['store'])}.</p></header>
<main>
<h2>1. {e(t1)}</h2>
<div class="step"><div class="app">Prior-auth checker · reads the record</div>
<p>{e(pa['policy'])}, as of {e(pa['as_of'])}. <b>{e(pa['headline'])}</b></p>
<table><thead><tr><th>Item</th><th>Status</th><th>Requirement</th></tr></thead><tbody>{rows}</tbody></table>
<p class="wb">Written back: {wb([pa['written_back']])}</p></div>

<h2>2. {e(t2)}</h2>
<div class="step"><div class="app">CareSignal · imports from the record, writes back</div>
<p>{e(p['name'])}, {p['age']}, {e(p['diagnosis'])}, {e(p['plan'])}. The treatment day comes from the CarePlan, not from {e(first)}.</p>
<p>{e(first)} checks in from home. <span class="pill {level}">{e(LEVEL[level])}</span> (rules v{e(tri['rules_version'])})</p>
<ul>{''.join(f'<li>{e(f)}</li>' for f in tri['findings'])}</ul>
<p>A nurse must call by {e(tri['respond_by'])}.</p>
<p class="wb">Written back: {wb(tri['written_back'])}</p></div>

<h2>3. {e(t3)}</h2>
<div class="step"><div class="app">EOB Explainer · reads the EOB from the record</div>
<p>The {e(claim['visit'])} and the plan's EOB ({claim['lines']} lines) join the record. The explainer runs in its built-in mode, so nothing leaves the machine.</p>
<pre>{e(claim['explanation'])}</pre></div>

<h2>Who wrote what to the record, and when</h2>
<p class="wb">Built from the final record alone: each resource's own date and its <code>meta.source</code>.</p>
<table class="tl"><thead><tr><th>Date</th><th>Day</th><th>What</th><th>Written by</th></tr></thead><tbody>{tl}</tbody></table>

<h2>The shared record at the end</h2>
<table><thead><tr><th>Resource</th><th>Count</th></tr></thead><tbody>{counts}</tbody></table>
<table><thead><tr><th>Written by</th><th>Resources</th></tr></thead><tbody>{by}</tbody></table>
<p class="wb">Every patient, value and organisation here is fictional. Not medical, billing or legal advice.</p>
</main></body></html>
"""


def compare_rows(results: list[dict]) -> list[tuple[str, list[str]]]:
    """One row per step: what happened to each patient."""
    def owed(r):
        v = r["claim"].get("owed")
        return f"{r['claim']['visit'].capitalize()}: ${v:,.2f} owed" if v is not None else r["claim"]["visit"]
    return [
        ("Prior auth", [r["prior_auth"]["headline"] for r in results]),
        ("Triage", [f"{LEVEL.get(r['triage']['level'], r['triage']['level'])}: {r['triage']['findings'][0]}"
                    for r in results]),
        ("Claim", [owed(r) for r in results]),
        ("Record", [f"{sum(r['record'].values())} resources from {len(r.get('writers', {}))} writers"
                    for r in results]),
    ]


NUMBERS = {1: "One", 2: "Two", 3: "Three"}


def index_page(results: list[dict]) -> str:
    e = h.escape
    head = "".join(f"<th><a href=\"{e(r['patient']['key'])}/journey.html\">{e(r['patient']['name'])}</a></th>"
                   for r in results)
    body = "".join(f"<tr><td><b>{e(step)}</b></td>{''.join(f'<td>{e(c)}</td>' for c in cells)}</tr>"
                   for step, cells in compare_rows(results))
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Care journeys</title>
<style>{CSS}</style></head><body>
<header><h1>Care journeys</h1>
<p>{NUMBERS.get(len(results), len(results))} fictional patients, the same three apps, one shared FHIR record each. The paths branch because the records differ, not because the code does.</p></header>
<main><table class="cmp"><thead><tr><th>Step</th>{head}</tr></thead><tbody>{body}</tbody></table>
<p class="wb">Open a patient for the full journey and the timeline of who wrote what. Every value is fictional.</p>
</main></body></html>
"""


def write_index(results: list[dict], out: Path) -> Path:
    path = out / "index.html"
    path.write_text(index_page(results))
    md = ["# Care journeys", "", "| Step | " + " | ".join(r["patient"]["name"] for r in results) + " |",
          "|---|" + "---|" * len(results)]
    md += [f"| {step} | " + " | ".join(cells) + " |" for step, cells in compare_rows(results)]
    (out / "index.md").write_text("\n".join(md) + "\n")
    return path


def write_reports(result: dict, out: Path) -> tuple[Path, Path]:
    md, html = out / "journey.md", out / "journey.html"
    md.write_text(markdown(result))
    html.write_text(page(result))
    return md, html
