"""Evaluate Jeonse Shield on the 30 synthetic cases.

Methods
  rules     — offline baseline: rule-based table parser + risk rules (no AI)
  agent     — Jeonse Shield: LLM Document agent + full agent workflow (needs ANTHROPIC_API_KEY)
  baseline  — single-prompt LLM: whole registry text + deposit + value -> label (needs key)

Metrics (per method, per layout)
  field accuracy   — senior debt, critical flags, last owner change all extracted correctly
  label accuracy   — safe / caution / danger matches the ground truth
  danger recall    — share of truly dangerous cases rated danger (most important: a miss = lost deposit)
  red-flag recall  — share of critical registry flags (압류, 신탁, ...) detected
  seconds per case

Run:  python eval/run_eval.py                 (all methods available)
      python eval/run_eval.py --methods rules
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import List, Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from jeonse_shield import config  # noqa: E402
from jeonse_shield.agents import document_agent, market_agent  # noqa: E402
from jeonse_shield.agents.supervisor import run_analysis  # noqa: E402
from jeonse_shield.llm import get_llm  # noqa: E402
from jeonse_shield.rules.risk_rules import assess_registry  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"


class BaselineAnswer(BaseModel):
    label: Literal["safe", "caution", "danger"]
    red_flags: List[str]
    reason: str


BASELINE_SYSTEM = """You are a Korean jeonse risk checker. Given a property registry, the deposit and the
estimated market value, classify the risk of losing the deposit as safe, caution or danger,
and list the registry red flags you found (Korean terms, e.g. 신탁, 압류, 가압류, 가처분, 경매개시결정)."""


def load_cases():
    return json.loads((config.SYNTHETIC / "cases.json").read_text(encoding="utf-8"))


def market_value(case):
    est, _ = market_agent.estimate(case["address"], case["area_m2"], case["building_type"])
    return est.mid_krw if est else None


def score_registry(reg, case):
    exp_flags = sorted(f for f in case["expected_flags"] if f != "RECENT_OWNER_CHANGE")
    got_flags = sorted(set(reg.critical_flags()))
    owner = reg.last_owner_change()
    return {
        "debt_ok": reg.senior_debt_krw() == case["senior_debt_krw"],
        "flags_ok": got_flags == exp_flags,
        "owner_ok": str(owner) == case["entries"][0]["registered_on"],
        "flags_found": len(set(exp_flags) & set(got_flags)), "flags_expected": len(exp_flags),
    }


def run_rules(case, pdf, llm):
    reg = document_agent.extract_with_rules(pdf)
    mv = market_value(case) if reg.address else None
    res = assess_registry(reg, case["deposit_krw"], mv, date.fromisoformat(case["analysis_date"]))
    return res.level, score_registry(reg, case)


def run_agent(case, pdf, llm):
    s = run_analysis(pdf, case["deposit_krw"], today=date.fromisoformat(case["analysis_date"]), llm=llm)
    if not str(s.get("extraction_method", "")).startswith("llm"):
        raise RuntimeError(f"agent did not use the LLM: {s.get('extraction_method')}")
    return s["report"]["level"], score_registry(s["registry"], case)


def run_baseline(case, pdf, llm):
    text = document_agent.mask(document_agent.extract_text(pdf))
    mv = market_value(case)
    prompt = (f"Analysis date: {case['analysis_date']}\nDeposit: ₩{case['deposit_krw']:,}\n"
              f"Estimated market value: ₩{mv:,}\n\nRegistry:\n{text}")
    ans = llm.structured(BASELINE_SYSTEM, prompt, BaselineAnswer)
    found = {k for k in ["경매개시결정", "가압류", "가처분", "신탁", "압류"] if any(k in f for f in ans.red_flags)}
    exp = {f for f in case["expected_flags"] if f != "RECENT_OWNER_CHANGE"}
    return ans.label, {"debt_ok": None, "flags_ok": found == exp, "owner_ok": None,
                       "flags_found": len(exp & found), "flags_expected": len(exp)}


METHODS = {"rules": run_rules, "agent": run_agent, "baseline": run_baseline}


def summarise(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (method, layout), g in df.groupby(["method", "layout"]):
        danger = g[g.expected == "danger"]
        field_cols = [c for c in ("debt_ok", "flags_ok", "owner_ok") if g[c].notna().all()]
        rows.append({
            "method": method, "layout": layout, "cases": len(g),
            "field_accuracy": round(g[field_cols].all(axis=1).mean(), 3) if field_cols else None,
            "label_accuracy": round((g.predicted == g.expected).mean(), 3),
            "danger_recall": round((danger.predicted == "danger").mean(), 3) if len(danger) else None,
            "red_flag_recall": round(g.flags_found.sum() / g.flags_expected.sum(), 3) if g.flags_expected.sum() else None,
            "sec_per_case": round(g.seconds.mean(), 2),
        })
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--methods", default="rules,agent,baseline")
    args = ap.parse_args()
    llm = get_llm()
    methods = [m for m in args.methods.split(",") if m == "rules" or llm is not None]
    if llm is None:
        print("No ANTHROPIC_API_KEY: running the offline 'rules' method only.")
    records = []
    for case in load_cases():
        pdf = (config.SYNTHETIC / "pdf" / f"{case['case_id']}.pdf").read_bytes()
        for m in methods:
            t = time.time()
            exc = None
            try:
                pred, sc = METHODS[m](case, pdf, llm)
            except Exception as e:
                exc = e
                pred, sc = "error", {"debt_ok": False, "flags_ok": False, "owner_ok": False, "flags_found": 0,
                                     "flags_expected": len([f for f in case["expected_flags"] if f != "RECENT_OWNER_CHANGE"])}
                print(f"{case['case_id']} {m}: {e}")
            records.append({"case": case["case_id"], "layout": case.get("layout", "A"), "method": m,
                            "expected": case["expected_label"], "predicted": pred,
                            "error": "" if pred != "error" else str(exc)[:300],
                            "seconds": round(time.time() - t, 2), **sc})
            print(f"{case['case_id']:4} {m:8} expected={case['expected_label']:7} predicted={pred}")
    OUT.mkdir(exist_ok=True)
    df = pd.DataFrame(records)
    df.to_csv(OUT / "per_case.csv", index=False)
    summary = summarise(df)
    summary.to_csv(OUT / "summary.csv", index=False)
    try:
        table = summary.to_markdown(index=False)  # needs the 'tabulate' package
    except ImportError:
        table = summary.to_string(index=False)
    (OUT / "summary.md").write_text(table, encoding="utf-8")
    print("\n" + summary.to_string(index=False))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        names = {"agent": "Jeonse Shield (agents)", "baseline": "Single-prompt LLM", "rules": "Rules only (no AI)"}
        pivot = summary.pivot(index="layout", columns="method", values="danger_recall").rename(columns=names)
        pivot.index = ["A: standard tables", "B: reformatted"][:len(pivot.index)]
        colors = {"Jeonse Shield (agents)": "#2b6cb0", "Single-prompt LLM": "#ed8936", "Rules only (no AI)": "#a0aec0"}
        ax = pivot.plot(kind="bar", rot=0, figsize=(7, 3.8), ylim=(0, 1.18), width=0.75,
                        color=[colors.get(c, "#888") for c in pivot.columns],
                        title="Share of dangerous registries correctly rated 'danger'")
        for container in ax.containers:
            ax.bar_label(container, labels=[f"{v:.0%}" for v in container.datavalues], fontsize=9, padding=2)
        ax.set_xlabel("")
        ax.set_ylabel("danger recall")
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, frameon=False, fontsize=9)
        ax.spines[["top", "right"]].set_visible(False)
        plt.tight_layout()
        plt.savefig(OUT / "danger_recall.png", dpi=150)
    except Exception as exc:
        print(f"(chart skipped: {exc})")


if __name__ == "__main__":
    main()
