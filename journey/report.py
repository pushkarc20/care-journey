"""Write the journey report as Markdown and as a single self-contained HTML page."""
from __future__ import annotations

import html as h
from pathlib import Path

STATUS = {"met": "Met", "not_met": "Not met", "missing": "Missing", "needs_review": "Needs review",
          "attestation_required": "Attestation required"}


def _status(s: str) -> str:
    return STATUS.get(s, s.replace("_", " ").capitalize())


def markdown(r: dict) -> str:
    pa, tri, claim = r["prior_auth"], r["triage"], r["claim"]
    p = tri["patient"]
    lines = [
        "# Maya's care journey",
        "",
        f"Run on {r['today']}. Record held in: {r['store']}. Maya is fictional; so is every value below.",
        "",
        "## 1. Prior authorization for her CPAP",
        "",
        f"Prior-auth checker, {pa['policy']}, as of {pa['as_of']}. **{pa['headline']}**",
        "",
        "| Item | Status | Requirement |",
        "|---|---|---|",
        *[f"| {i['id']} | {_status(i['status'])} | {i['requirement']} |" for i in pa["items"]],
        "",
        f"Written back to the record: `{pa['written_back']}`.",
        "",
        "## 2. A fever on chemotherapy day " + str(p["cycle_day"]),
        "",
        f"CareSignal imported {p['name']}, {p['age']}, {p['diagnosis']}, {p['plan']}, from the record. "
        f"Today is day {p['cycle_day']} of the cycle, taken from the CarePlan, not from her.",
        "",
        f"She checked in from home. Graded **{tri['level'].upper()}** by rules v{tri['rules_version']}:",
        "",
        *[f"- {f}" for f in tri["findings"]],
        "",
        f"A nurse must call by {tri['respond_by']}. Written back to the record: "
        + ", ".join(f"`{w}`" for w in tri["written_back"]) + ".",
        "",
        "## 3. The bill for the emergency visit",
        "",
        f"The emergency encounter and `{claim['eob']}` ({claim['lines']} lines) were added to the record. "
        "The EOB Explainer read the EOB from the record and explained it in its built-in mode, "
        "so nothing left the machine:",
        "",
        "```",
        claim["explanation"],
        "```",
        "",
        "## The shared record at the end",
        "",
        "| Resource | Count |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in r["record"].items()],
        "",
    ]
    return "\n".join(lines)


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
.red{background:var(--red)}.met{color:var(--grn);font-weight:600}.att{color:var(--amb);font-weight:600}
pre{white-space:pre-wrap;background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:14px;font-size:14px}
code{font-size:14px}.wb{font-size:14px;color:var(--mute)}
"""


def page(r: dict) -> str:
    e = h.escape
    pa, tri, claim = r["prior_auth"], r["triage"], r["claim"]
    p = tri["patient"]
    rows = "".join(
        f"<tr><td>{e(i['id'])}</td><td class=\"{'met' if i['status'] == 'met' else 'att'}\">{e(_status(i['status']))}"
        f"</td><td>{e(i['requirement'])}</td></tr>" for i in pa["items"])
    counts = "".join(f"<tr><td>{e(k)}</td><td>{v}</td></tr>" for k, v in r["record"].items())
    wb = lambda xs: ", ".join(f"<code>{e(x)}</code>" for x in xs)  # noqa: E731
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Maya's care journey</title>
<style>{CSS}</style></head><body>
<header><h1>Maya's care journey</h1>
<p>One fictional patient, one shared FHIR record, three separate apps. Run on {e(r['today'])}. Record held in: {e(r['store'])}.</p></header>
<main>
<h2>1. Getting her CPAP approved</h2>
<div class="step"><div class="app">Prior-auth checker · reads the record</div>
<p>{e(pa['policy'])}, as of {e(pa['as_of'])}. <b>{e(pa['headline'])}</b></p>
<table><thead><tr><th>Item</th><th>Status</th><th>Requirement</th></tr></thead><tbody>{rows}</tbody></table>
<p class="wb">Written back: {wb([pa['written_back']])}</p></div>

<h2>2. A fever on chemotherapy day {p['cycle_day']}</h2>
<div class="step"><div class="app">CareSignal · imports from the record, writes back</div>
<p>{e(p['name'])}, {p['age']}, {e(p['diagnosis'])}, {e(p['plan'])}. The cycle day comes from her CarePlan, not from her.</p>
<p>She checks in from home. <span class="pill red">{e(tri['level'].upper())}</span> (rules v{e(tri['rules_version'])})</p>
<ul>{''.join(f'<li>{e(f)}</li>' for f in tri['findings'])}</ul>
<p>A nurse must call by {e(tri['respond_by'])}.</p>
<p class="wb">Written back: {wb(tri['written_back'])}</p></div>

<h2>3. The bill for the emergency visit</h2>
<div class="step"><div class="app">EOB Explainer · reads the EOB from the record</div>
<p>The emergency encounter and the plan's EOB ({claim['lines']} lines) join the record. The explainer runs in its built-in mode, so nothing leaves the machine.</p>
<pre>{e(claim['explanation'])}</pre></div>

<h2>The shared record at the end</h2>
<table><thead><tr><th>Resource</th><th>Count</th></tr></thead><tbody>{counts}</tbody></table>
<p class="wb">Every patient, value and organisation here is fictional. Not medical, billing or legal advice.</p>
</main></body></html>
"""


def write_reports(result: dict, out: Path) -> tuple[Path, Path]:
    md, html = out / "journey.md", out / "journey.html"
    md.write_text(markdown(result))
    html.write_text(page(result))
    return md, html
