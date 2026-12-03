"""Optional LangSmith tracing (observability).

Off unless .env has LANGSMITH_TRACING=true and LANGSMITH_API_KEY. When on, every agent step
and every Claude call appears as a named, nested run in smith.langchain.com (project
LANGSMITH_PROJECT): inputs, outputs, latency, tokens and errors. LangGraph adds its own
graph/node runs automatically under the same parent.

Tracing must never break the app: if the library is missing or the key is wrong, functions
run untraced. PDF bytes are never sent (replaced by their size). Traces leave your computer,
so use synthetic or anonymised registries while tracing is on.
"""
from __future__ import annotations

import os
from typing import Any, Callable, Dict

from . import config  # noqa: F401  (loads .env before we read the switches)


def enabled() -> bool:
    return os.getenv("LANGSMITH_TRACING", "").strip().lower() == "true" and bool(config.key("LANGSMITH_API_KEY"))


def _clean_inputs(inputs: Dict[str, Any]) -> Dict[str, Any]:
    out = {}
    for k, v in inputs.items():
        if k in ("llm", "self"):
            continue
        out[k] = f"<{len(v)} bytes>" if isinstance(v, (bytes, bytearray)) else v
    return out


def traced(name: str, run_type: str = "chain") -> Callable:
    """Decorator: a named LangSmith run when tracing is on, a no-op otherwise."""
    def deco(fn: Callable) -> Callable:
        if not enabled():
            return fn
        try:
            from langsmith import traceable
            return traceable(name=name, run_type=run_type, process_inputs=_clean_inputs)(fn)
        except Exception:
            return fn
    return deco


def wrap_client(client):
    """Wrap the Anthropic client so each Claude call (prompt, answer, tokens) is traced."""
    if not enabled():
        return client
    try:
        from langsmith.wrappers import wrap_anthropic
        return wrap_anthropic(client)
    except Exception:
        return client


def status() -> str:
    if not enabled():
        return "off"
    try:
        import langsmith  # noqa: F401
    except ImportError:
        return "on in .env, but the 'langsmith' package is missing (pip install -r requirements.txt)"
    return f"on (project: {os.getenv('LANGSMITH_PROJECT') or 'default'})"
