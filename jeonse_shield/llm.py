"""Thin wrapper around the Anthropic API.

- text():        plain generation
- structured():  forces the model to return JSON that matches a Pydantic schema
                 (tool use with tool_choice), so agents never parse free text.

get_llm() returns None when no API key is configured; every agent then falls back
to a deterministic method and says so in the trace. This keeps the demo usable offline.
"""
from __future__ import annotations

import copy
import time
from typing import Type, TypeVar

from pydantic import BaseModel

from . import config
from .tracing import wrap_client

T = TypeVar("T", bound=BaseModel)


def _inline_refs(schema: dict) -> dict:
    """Replace $ref/$defs from Pydantic's JSON schema with inline definitions."""
    defs = schema.get("$defs", {})

    def walk(node):
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].split("/")[-1]
                return walk(copy.deepcopy(defs[name]))
            return {k: walk(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(schema)


def _json_from_text(text: str) -> dict:
    """Extract the first JSON object from a text answer (handles ```json fences)."""
    import json

    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in the answer")
    return json.loads(text[start:end + 1])


class LLM:
    def __init__(self, model: str | None = None):
        import anthropic  # imported here so the rest of the package works without it

        self.client = wrap_client(anthropic.Anthropic(api_key=config.key("ANTHROPIC_API_KEY")))
        self.model = model or config.LLM_MODEL
        self.calls = 0
        self.seconds = 0.0

    def _create(self, **kwargs):
        start = time.time()
        try:
            return self.client.messages.create(model=self.model, **kwargs)
        finally:
            self.calls += 1
            self.seconds += time.time() - start

    def text(self, system: str, prompt: str, max_tokens: int = 1500) -> str:
        resp = self._create(max_tokens=max_tokens, system=system,
                            messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()

    def structured(self, system: str, prompt: str, schema: Type[T], max_tokens: int = 4000) -> T:
        tool = {
            "name": "record_result",
            "description": f"Record the result as a {schema.__name__} object.",
            "input_schema": _inline_refs(schema.model_json_schema()),
        }
        # Some newer models reject a *forced* tool_choice, so we use "auto" plus a clear
        # instruction, and accept a JSON answer in plain text as a fallback.
        system = (system + "\n\nAlways return your answer by calling the record_result tool exactly once. "
                  "If you cannot call tools, reply with only the JSON object.")
        messages = [{"role": "user", "content": prompt}]
        last_error = None
        for _ in range(2):
            resp = self._create(max_tokens=max_tokens, system=system, messages=messages,
                                tools=[tool], tool_choice={"type": "auto"})
            text = ""
            for block in resp.content:
                kind = getattr(block, "type", "")
                if kind == "tool_use":
                    return schema.model_validate(block.input)
                if kind == "text":
                    text += block.text
            try:
                return schema.model_validate(_json_from_text(text))
            except Exception as exc:  # ask once more, explicitly
                last_error = exc
                messages = messages + [{"role": "assistant", "content": text or "(no answer)"},
                                       {"role": "user", "content": "Please call the record_result tool now."}]
        raise RuntimeError(f"The model did not return structured output ({last_error})")


def get_llm() -> LLM | None:
    if not config.key("ANTHROPIC_API_KEY"):
        return None
    try:
        return LLM()
    except ImportError:
        return None
