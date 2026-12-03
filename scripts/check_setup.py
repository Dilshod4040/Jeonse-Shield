"""Check that your installation and .env keys work.  Run:  python scripts/check_setup.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jeonse_shield import config  # noqa: E402
from jeonse_shield.llm import get_llm  # noqa: E402
from jeonse_shield.tracing import status as tracing_status  # noqa: E402

for pkg in ["anthropic", "langgraph", "streamlit", "pdfplumber", "sklearn", "pandas", "langsmith"]:
    try:
        __import__(pkg)
        print(f"package {pkg:<11} OK")
    except ImportError:
        print(f"package {pkg:<11} MISSING  ->  pip install -r requirements.txt")

llm = get_llm()
if llm is None:
    print("\nNo ANTHROPIC_API_KEY in .env -> the app runs in OFFLINE mode (rules + templates).")
else:
    try:
        print("\nLLM OK ->", llm.text("Answer in one sentence.", "Explain the Korean term 근저당 in Uzbek."))
    except Exception as exc:
        print(f"\nLLM ERROR: {exc}\n(check the key, billing credit, or set LLM_MODEL in .env)")

for k in ["DATA_GO_KR_API_KEY", "KAKAO_REST_API_KEY"]:
    print(f"{k}: {'set' if config.key(k) else 'not set (optional: live price data)'}")
print("LangSmith tracing:", tracing_status())
