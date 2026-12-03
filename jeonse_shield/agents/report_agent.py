"""⑦ Report agent: assemble the final report and translate it into the tenant's language."""
from __future__ import annotations

import html
from typing import Dict, List

from pydantic import BaseModel

from .. import config

LEVEL_TEXT = {
    "safe": "🟢 SAFE — no major red flags found",
    "caution": "🟡 CAUTION — sign only after the issues below are resolved",
    "danger": "🔴 DANGER — high risk of losing your deposit",
}
DISCLAIMER = ("Jeonse Shield provides decision support, not legal advice. Verify the registry again on the "
              "balance payment day. Free help: HUG 1566-9009, Korea Legal Aid 132.")


class Translation(BaseModel):
    texts: List[str]


def build(state: Dict) -> Dict:
    risk, reg = state["risk"], state["registry"]
    return {
        "level": risk.level,
        "headline": LEVEL_TEXT[risk.level],
        "ratio": risk.ratio,
        "address": reg.address,
        "deposit_krw": state["deposit_krw"],
        "market": state["market"].model_dump() if state.get("market") else None,
        "findings": [
            {"code": f.code, "level": f.level, "fact": f.message, "evidence": f.evidence,
             "explanation": state["explanations"].get(f.code, "")}
            for f in sorted(risk.findings, key=lambda f: {"danger": 0, "caution": 1, "safe": 2}[f.level])
        ],
        "actions": state["actions"],
        "clauses": [{"id": c["id"], "title": c["title"], "text": c["text"]} for c in state["clauses"]],
        "sources": [{"id": r["id"], "source": r["source"]} for r in state["legal_refs"]],
        "escalate": state["verification"]["escalate"],
        "escalate_reasons": state["verification"]["escalate_reasons"],
        "disclaimer": DISCLAIMER,
        "language": "English",
    }


def translate(report: Dict, language: str, llm=None) -> Dict:
    """Translate the human-readable strings. Numbers, codes, clauses (already Korean) stay as they are."""
    if language == "English" or llm is None:
        return report
    texts = [report["headline"]] + [f["explanation"] for f in report["findings"]] + report["actions"] + [report["disclaimer"]]
    target = config.LANGUAGES.get(language, language)
    system = (f"Translate each string into {target}. Keep every number, ₩ amount, percentage and Korean legal term "
              f"exactly as written (you may add a short {target} gloss in brackets). Return the same number of strings, in order.")
    try:
        out = llm.structured(system, "\n".join(f"{i}. {t}" for i, t in enumerate(texts)), Translation).texts
        if len(out) != len(texts):
            return report
    except Exception:
        return report
    r = dict(report, language=language, findings=[dict(f) for f in report["findings"]])
    r["headline"] = out[0]
    n = len(r["findings"])
    for i, f in enumerate(r["findings"]):
        f["explanation"] = out[1 + i]
    r["actions"] = out[1 + n:1 + n + len(report["actions"])]
    r["disclaimer"] = out[-1]
    return r


def to_markdown(r: Dict) -> str:
    lines = [f"# Jeonse Shield report", f"**{r['headline']}**", "",
             f"- Address: {r['address']}", f"- Deposit: ₩{r['deposit_krw']:,}"]
    if r["market"]:
        m = r["market"]
        lines.append(f"- Market value: ₩{m['mid_krw']:,} (range ₩{m['low_krw']:,} – ₩{m['high_krw']:,}; "
                     f"{m['n_comparables']} comparables; confidence {m['confidence']}; source {m['source']})")
    if r["ratio"] is not None:
        lines.append(f"- (Senior debt + deposit) / value: **{r['ratio']:.0%}**")
    lines += ["", "## Findings"]
    icon = {"danger": "🔴", "caution": "🟡", "safe": "🟢"}
    for f in r["findings"]:
        lines += [f"- {icon[f['level']]} **{f['fact']}**  ", f"  {f['explanation']}  ", f"  _Evidence: {f['evidence']}_"]
    lines += ["", "## What to do"] + [f"{i}. {a}" for i, a in enumerate(r["actions"], 1)]
    lines += ["", "## Protective clauses (특약) to add"] + [f"- **{c['title']}** — {c['text']}" for c in r["clauses"]]
    if r["escalate"]:
        lines += ["", f"> ⚠️ Recommended: talk to HUG (1566-9009) or legal aid (132) before signing "
                      f"({', '.join(r['escalate_reasons'])})."]
    lines += ["", "## Sources"] + [f"- [{s['id']}] {s['source']}" for s in r["sources"]]
    lines += ["", f"_{r['disclaimer']}_"]
    return "\n".join(lines)


def to_html(r: Dict) -> str:
    """Self-contained HTML page (download / offline backup for the presentation)."""
    e = html.escape
    color = {"safe": "#1b7f3b", "caution": "#b7791f", "danger": "#c53030"}
    rows = []
    if r["market"]:
        m = r["market"]
        rows.append(f"<li>Market value: ₩{m['mid_krw']:,} (₩{m['low_krw']:,} – ₩{m['high_krw']:,}; "
                    f"{m['n_comparables']} comparables, {e(m['confidence'])} confidence, {e(m['source'])})</li>")
    if r["ratio"] is not None:
        rows.append(f"<li>(Senior debt + deposit) / value: <b>{r['ratio']:.0%}</b></li>")
    findings = "".join(
        f"<div class='f' style='border-color:{color[f['level']]}'><b>{e(f['fact'])}</b><br>{e(f['explanation'])}"
        f"<br><small>Evidence: {e(f['evidence'])}</small></div>" for f in r["findings"])
    actions = "".join(f"<li>{e(a)}</li>" for a in r["actions"])
    clauses = "".join(f"<li><b>{e(c['title'])}</b><br>{e(c['text'])}</li>" for c in r["clauses"])
    sources = "".join(f"<li>[{e(s['id'])}] {e(s['source'])}</li>" for s in r["sources"])
    esc = (f"<p class='warn'>⚠️ Recommended: talk to HUG (1566-9009) or legal aid (132) before signing "
           f"({e(', '.join(r['escalate_reasons']))}).</p>") if r["escalate"] else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jeonse Shield report</title><style>
body{{font-family:system-ui,'Noto Sans KR','Malgun Gothic',sans-serif;max-width:860px;margin:28px auto;padding:0 16px;line-height:1.55;color:#1d2433}}
.head{{background:{color[r['level']]};color:#fff;padding:14px 18px;border-radius:10px;font-size:1.25em;font-weight:700}}
.f{{border-left:6px solid;padding:8px 12px;margin:10px 0;background:#f7f8fa;border-radius:6px}}
.warn{{background:#fff4e5;padding:10px 14px;border-radius:8px}} h2{{margin-top:26px}} small{{color:#555}}
</style></head><body>
<h1>🛡️ Jeonse Shield report</h1><div class="head">{e(r['headline'])}</div>
<ul><li>Address: {e(r['address'])}</li><li>Deposit: ₩{r['deposit_krw']:,}</li>{''.join(rows)}</ul>{esc}
<h2>Findings</h2>{findings}<h2>What to do</h2><ol>{actions}</ol>
<h2>Protective clauses (특약) to add</h2><ul>{clauses}</ul><h2>Sources</h2><ul>{sources}</ul>
<p><small>{e(r['disclaimer'])}</small></p></body></html>"""
