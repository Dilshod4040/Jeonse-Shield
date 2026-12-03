"""⑦ Report agent: assemble the final report and translate it into the tenant's language."""
from __future__ import annotations

import html
import json
import re
from typing import Dict, List

from pydantic import BaseModel

from .. import config
from ..tracing import traced

LEVEL_TEXT = {
    "safe": "🟢 SAFE — no major red flags found",
    "caution": "🟡 CAUTION — sign only after the issues below are resolved",
    "danger": "🔴 DANGER — high risk of losing your deposit",
}
DISCLAIMER = ("Jeonse Shield provides decision support, not legal advice. Verify the registry again on the "
              "balance payment day. Free help: HUG 1566-9009, Korea Legal Aid 132.")


LABELS = {
    "English": dict(report="Jeonse Shield report", address="Address", deposit="Deposit", market="Market value",
                    ratio="(Senior debt + deposit) / value", findings="Findings", evidence="Evidence",
                    todo="What to do", clauses="Protective clauses (특약) to add", sources="Sources",
                    comparables="comparables", confidence="confidence"),
    "O'zbekcha": dict(report="Jeonse Shield hisoboti", address="Manzil", deposit="Depozit", market="Bozor qiymati",
                      ratio="(Oldingi qarz + depozit) / qiymat", findings="Aniqlangan holatlar", evidence="Dalil",
                      todo="Nima qilish kerak", clauses="Shartnomaga qo'shiladigan himoya bandlari (특약)",
                      sources="Manbalar", comparables="o'xshash savdo", confidence="ishonchlilik"),
    "한국어": dict(report="Jeonse Shield 보고서", address="주소", deposit="보증금", market="시세",
                ratio="(선순위 채권 + 보증금) / 시세", findings="점검 결과", evidence="근거", todo="해야 할 일",
                clauses="추가할 특약", sources="출처", comparables="비교 거래", confidence="신뢰도"),
    "Русский": dict(report="Отчёт Jeonse Shield", address="Адрес", deposit="Депозит", market="Рыночная стоимость",
                    ratio="(Старший долг + депозит) / стоимость", findings="Выявленные риски", evidence="Основание",
                    todo="Что делать", clauses="Защитные условия (특약) для договора", sources="Источники",
                    comparables="сравнимых сделок", confidence="достоверность"),
    "Tiếng Việt": dict(report="Báo cáo Jeonse Shield", address="Địa chỉ", deposit="Tiền đặt cọc",
                       market="Giá trị thị trường", ratio="(Nợ ưu tiên + tiền cọc) / giá trị",
                       findings="Kết quả kiểm tra", evidence="Căn cứ", todo="Việc cần làm",
                       clauses="Điều khoản bảo vệ (특약) nên thêm", sources="Nguồn",
                       comparables="giao dịch so sánh", confidence="độ tin cậy"),
}


def labels(language: str) -> Dict[str, str]:
    return LABELS.get(language, LABELS["English"])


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
        "escalation_text": ("Recommended: talk to HUG (1566-9009) or legal aid (132) before signing ("
                            + ", ".join(state["verification"]["escalate_reasons"]) + ")."),
        "disclaimer": DISCLAIMER,
        "language": "English",
    }


_NUMBERING = re.compile(r"^\s*\d+[.)]\s+")


@traced("⑦ Report agent (translation)")
def translate(report: Dict, language: str, llm=None) -> Dict:
    """Translate the human-readable strings. Numbers, codes and the Korean clauses stay as they are."""
    if language == "English" or llm is None:
        return report
    f_list = report["findings"]
    texts = ([report["headline"]] + [f["fact"] for f in f_list] + [f["explanation"] for f in f_list]
             + report["actions"] + [report["escalation_text"], report["disclaimer"]])
    target = config.LANGUAGES.get(language, language)
    system = (f"Translate each string of the JSON list into {target}. Keep every number, ₩ amount, percentage, "
              f"phone number and Korean legal term exactly as written (you may add a short {target} gloss in "
              f"brackets). Also translate the words inside formula lines such as '(senior debt ... + deposit ...) / "
              f"market value ... = 64%'. Return the same number of strings, in the same order, without numbering.")
    try:
        out = llm.structured(system, json.dumps(texts, ensure_ascii=False), Translation).texts
        if len(out) != len(texts):
            return report
    except Exception:
        return report
    out = [_NUMBERING.sub("", t) if not _NUMBERING.match(src) else t for t, src in zip(out, texts)]
    n, a = len(f_list), len(report["actions"])
    r = dict(report, language=language, findings=[dict(f) for f in f_list])
    r["headline"] = out[0]
    for i, f in enumerate(r["findings"]):
        f["fact"], f["explanation"] = out[1 + i], out[1 + n + i]
    r["actions"] = out[1 + 2 * n:1 + 2 * n + a]
    r["escalation_text"], r["disclaimer"] = out[-2], out[-1]
    return r


def to_markdown(r: Dict) -> str:
    L = labels(r.get("language", "English"))
    lines = [f"# {L['report']}", f"**{r['headline']}**", "",
             f"- {L['address']}: {r['address']}", f"- {L['deposit']}: ₩{r['deposit_krw']:,}"]
    if r["market"]:
        m = r["market"]
        lines.append(f"- {L['market']}: ₩{m['mid_krw']:,} (₩{m['low_krw']:,} – ₩{m['high_krw']:,}; "
                     f"{m['n_comparables']} {L['comparables']}; {L['confidence']}: {m['confidence']}; {m['source']})")
    if r["ratio"] is not None:
        lines.append(f"- {L['ratio']}: **{r['ratio']:.0%}**")
    lines += ["", f"## {L['findings']}"]
    icon = {"danger": "🔴", "caution": "🟡", "safe": "🟢"}
    for f in r["findings"]:
        lines += [f"- {icon[f['level']]} **{f['fact']}**  ", f"  {f['explanation']}  ", f"  _{L['evidence']}: {f['evidence']}_"]
    lines += ["", f"## {L['todo']}"] + [f"{i}. {a}" for i, a in enumerate(r["actions"], 1)]
    lines += ["", f"## {L['clauses']}"] + [f"- **{c['title']}** — {c['text']}" for c in r["clauses"]]
    if r["escalate"]:
        lines += ["", f"> ⚠️ {r['escalation_text']}"]
    lines += ["", f"## {L['sources']}"] + [f"- [{s['id']}] {s['source']}" for s in r["sources"]]
    lines += ["", f"_{r['disclaimer']}_"]
    return "\n".join(lines)


def to_html(r: Dict) -> str:
    """Self-contained HTML page (download / offline backup for the presentation)."""
    e = html.escape
    L = labels(r.get("language", "English"))
    color = {"safe": "#1b7f3b", "caution": "#b7791f", "danger": "#c53030"}
    rows = []
    if r["market"]:
        m = r["market"]
        rows.append(f"<li>{e(L['market'])}: ₩{m['mid_krw']:,} (₩{m['low_krw']:,} – ₩{m['high_krw']:,}; "
                    f"{m['n_comparables']} {e(L['comparables'])}, {e(L['confidence'])}: {e(m['confidence'])}, "
                    f"{e(m['source'])})</li>")
    if r["ratio"] is not None:
        rows.append(f"<li>{e(L['ratio'])}: <b>{r['ratio']:.0%}</b></li>")
    findings = "".join(
        f"<div class='f' style='border-color:{color[f['level']]}'><b>{e(f['fact'])}</b><br>{e(f['explanation'])}"
        f"<br><small>{e(L['evidence'])}: {e(f['evidence'])}</small></div>" for f in r["findings"])
    actions = "".join(f"<li>{e(a)}</li>" for a in r["actions"])
    clauses = "".join(f"<li><b>{e(c['title'])}</b><br>{e(c['text'])}</li>" for c in r["clauses"])
    sources = "".join(f"<li>[{e(s['id'])}] {e(s['source'])}</li>" for s in r["sources"])
    esc = f"<p class='warn'>⚠️ {e(r['escalation_text'])}</p>" if r["escalate"] else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jeonse Shield report</title><style>
body{{font-family:system-ui,'Noto Sans KR','Malgun Gothic',sans-serif;max-width:860px;margin:28px auto;padding:0 16px;line-height:1.55;color:#1d2433}}
.head{{background:{color[r['level']]};color:#fff;padding:14px 18px;border-radius:10px;font-size:1.25em;font-weight:700}}
.f{{border-left:6px solid;padding:8px 12px;margin:10px 0;background:#f7f8fa;border-radius:6px}}
.warn{{background:#fff4e5;padding:10px 14px;border-radius:8px}} h2{{margin-top:26px}} small{{color:#555}}
</style></head><body>
<h1>🛡️ {e(L['report'])}</h1><div class="head">{e(r['headline'])}</div>
<ul><li>{e(L['address'])}: {e(r['address'])}</li><li>{e(L['deposit'])}: ₩{r['deposit_krw']:,}</li>{''.join(rows)}</ul>{esc}
<h2>{e(L['findings'])}</h2>{findings}<h2>{e(L['todo'])}</h2><ol>{actions}</ol>
<h2>{e(L['clauses'])}</h2><ul>{clauses}</ul><h2>{e(L['sources'])}</h2><ul>{sources}</ul>
<p><small>{e(r['disclaimer'])}</small></p></body></html>"""
