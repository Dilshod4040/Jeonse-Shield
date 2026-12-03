"""⑥ Verifier agent.

Checks before anything reaches the tenant:
  1. every finding has evidence (a registry line or the market source);
  2. explanations contain no number that is not in the facts or cited passages
     (catches hallucinated amounts / percentages);
  3. optional LLM-as-judge: is each explanation supported by its fact?
Decides: "pass", "recheck" (send back to the Risk Analyst once) or "pass" + escalate=True
(danger rating or low-confidence inputs -> recommend HUG / legal-aid consultation).
"""
from __future__ import annotations

import re
from typing import Dict, List

from pydantic import BaseModel, Field

from ..tracing import traced

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set:
    return {n.replace(",", "").rstrip(".") for n in _NUM.findall(text or "")}


def _with_unit_forms(nums: set) -> set:
    """₩200,000,000 may legitimately be written as 200 million, 2억 or 20000만원."""
    out = set(nums)
    for n in nums:
        try:
            v = float(n)
        except ValueError:
            continue
        out.add(str(round(v)))
        for unit in (1e4, 1e6, 1e8, 1e9):
            if v >= unit:
                q = v / unit
                out |= {f"{q:g}", f"{q:.1f}", f"{q:.2f}", str(round(q)), str(int(q))}
    return out | {str(i) for i in range(0, 11)}  # small counts ("2 years", "1번") are always allowed


class Judgement(BaseModel):
    unsupported_codes: List[str] = Field(default_factory=list,
                                         description="codes whose explanation is not supported by the fact")
    comment: str = ""


JUDGE_SYSTEM = """You are the Verifier of Jeonse Shield. For each finding, check that the explanation is
fully supported by the fact and the passages and does not contradict them. Return the codes of
unsupported explanations (empty list if all are fine)."""


@traced("⑥ Verifier agent")
def verify(findings, explanations: Dict[str, str], refs: List[Dict], market, extraction_method: str,
           level: str, llm=None) -> Dict:
    issues = []
    allowed = set()
    for f in findings:
        allowed |= _numbers(f.message) | _numbers(f.evidence)
    for r in refs:
        allowed |= _numbers(r["text"])
    allowed = _with_unit_forms(allowed)
    for f in findings:
        if not f.evidence:
            issues.append(f"{f.code}: no evidence")
        extra = _numbers(explanations.get(f.code, "")) - allowed
        if extra:
            issues.append(f"{f.code}: explanation contains unverified numbers {sorted(extra)}")
    judge_comment = ""
    if llm is not None and not issues:
        try:
            facts = "\n".join(f"- {f.code}: fact: {f.message} | explanation: {explanations.get(f.code, '')}" for f in findings)
            passages = "\n".join(f"[{r['id']}] {r['text']}" for r in refs)
            j = llm.structured(JUDGE_SYSTEM, f"{facts}\n\nPassages:\n{passages}", Judgement)
            issues += [f"{c}: judged unsupported" for c in j.unsupported_codes]
            judge_comment = j.comment
        except Exception as exc:
            judge_comment = f"judge unavailable ({exc.__class__.__name__})"
    reasons = []
    if level == "danger":
        reasons.append("danger rating")
    if market is None or market.confidence == "low":
        reasons.append("market value has low confidence")
    return {"status": "recheck" if issues else "pass", "issues": issues, "escalate": bool(reasons),
            "escalate_reasons": reasons, "judge_comment": judge_comment}
