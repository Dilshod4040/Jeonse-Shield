"""⑤ Risk Analyst agent.

Numbers come ONLY from rules/risk_rules.py. The LLM writes a plain-language
explanation for each finding; it is told not to introduce new numbers, and the
Verifier checks that it did not. Without an API key, template explanations are used.
"""
from __future__ import annotations

from typing import Dict, List

from pydantic import BaseModel, Field

from ..tracing import traced

SYSTEM = """You are the Risk Analyst of Jeonse Shield, explaining jeonse risk findings to a tenant
who may not know Korean law. For each finding write 2 short sentences in plain English:
what it means and why it matters for the tenant's deposit.
STRICT RULES: use only facts from the finding and the cited passages; do not add, change or
round any number; do not give legal advice; keep Korean terms in brackets, e.g. seizure (압류)."""


class Explanation(BaseModel):
    code: str
    explanation: str


class Explanations(BaseModel):
    items: List[Explanation] = Field(default_factory=list)


def template_explanations(findings, refs: List[Dict]) -> Dict[str, str]:
    by_id = {r["id"]: r for r in refs}
    from .legal_rag_agent import FINDING_REFS
    out = {}
    for f in findings:
        ref = next((by_id[i] for i in FINDING_REFS.get(f.code, []) if i in by_id), None)
        out[f.code] = (ref["text"].split(". ")[0].rstrip(".") + ".") if ref else f.message
    return out


@traced("⑤ Risk Analyst agent")
def explain(findings, refs: List[Dict], llm=None, use_templates: bool = False) -> tuple[Dict[str, str], str]:
    """Returns ({finding code: explanation}, method)."""
    if llm is None or use_templates:
        return template_explanations(findings, refs), "template"
    facts = "\n".join(f"- code={f.code} level={f.level} fact: {f.message} (evidence: {f.evidence})" for f in findings)
    passages = "\n".join(f"[{r['id']}] {r['text']}" for r in refs)
    try:
        res = llm.structured(SYSTEM, f"Findings:\n{facts}\n\nPassages:\n{passages}", Explanations)
        got = {i.code: i.explanation for i in res.items}
        base = template_explanations(findings, refs)
        return {f.code: got.get(f.code) or base[f.code] for f in findings}, "llm"
    except Exception as exc:
        return template_explanations(findings, refs), f"template (AI error: {str(exc)[:120]})"
