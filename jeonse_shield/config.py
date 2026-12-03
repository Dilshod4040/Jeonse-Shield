"""Central configuration. Values come from the .env file (never commit it)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=True)  # always the project's .env, whatever the start folder
except ImportError:  # python-dotenv not installed: rely on real environment variables
    pass
DATA = ROOT / "data"
SYNTHETIC = DATA / "synthetic"
LEGAL_KB = DATA / "legal" / "kb.jsonl"

LLM_MODEL = os.getenv("LLM_MODEL") or "claude-sonnet-5-5"


def key(name: str) -> str | None:
    value = os.getenv(name, "").strip()
    return value or None


LANGUAGES = {
    "English": "English",
    "O'zbekcha": "Uzbek (Latin script)",
    "한국어": "Korean",
    "Русский": "Russian",
    "Tiếng Việt": "Vietnamese",
}
