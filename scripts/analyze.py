"""Command-line analysis — also produces backup reports for the presentation.

  python scripts/analyze.py data/synthetic/pdf/S05.pdf --deposit 110 --lang "O'zbekcha"
  python scripts/analyze.py --backup        # all demo cases -> docs/demo/*.html
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jeonse_shield import config  # noqa: E402
from jeonse_shield.agents import report_agent  # noqa: E402
from jeonse_shield.agents.supervisor import run_analysis  # noqa: E402
from jeonse_shield.llm import get_llm  # noqa: E402

DEMO = ["S04", "S05", "S08", "S16", "V05"]


def analyse(path: Path, deposit_krw: int, lang: str, today: date, llm):
    s = run_analysis(path.read_bytes(), deposit_krw, language=lang, today=today, llm=llm)
    for step in s["log"]:
        print(f"  {step['agent']:<16} {step['message']}")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="?")
    ap.add_argument("--deposit", type=float, help="deposit in ₩ million")
    ap.add_argument("--value", type=float, help="your market value estimate in ₩ million (optional)")
    ap.add_argument("--lang", default="English", choices=list(config.LANGUAGES))
    ap.add_argument("--backup", action="store_true", help="generate demo reports in docs/demo/")
    a = ap.parse_args()
    llm = get_llm()
    print("Mode:", f"AI ({llm.model})" if llm else "offline (no API key)")
    if a.backup:
        cases = {c["case_id"]: c for c in json.loads((config.SYNTHETIC / "cases.json").read_text(encoding="utf-8"))}
        out = config.ROOT / "docs" / "demo"
        out.mkdir(parents=True, exist_ok=True)
        for cid in DEMO:
            c = cases[cid]
            print(f"\n{cid}: {c['note']}")
            s = analyse(config.SYNTHETIC / "pdf" / f"{cid}.pdf", c["deposit_krw"], a.lang,
                        date.fromisoformat(c["analysis_date"]), llm)
            (out / f"{cid}_report.html").write_text(report_agent.to_html(s["report"]), encoding="utf-8")
        print(f"\nSaved to {out}")
        return
    if not a.pdf or not a.deposit:
        ap.error("give a PDF and --deposit (or use --backup)")
    s = analyse(Path(a.pdf), int(a.deposit * 1e6), a.lang, date.today(), llm)
    if s.get("missing"):
        sys.exit(f"Missing: {s['missing']}")
    print("\n" + report_agent.to_markdown(s["report"]))


if __name__ == "__main__":
    main()
