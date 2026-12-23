"""Layer 2 · the agent loop (#8). One model call per step, tools in between, max 5 tool calls.

The model is reached through a `ModelClient`: anything with
    create(system: str, messages: list, tools: list) -> dict
returning {"stop_reason", "content": [blocks], "usage": {"input_tokens", "output_tokens"}}.
Production uses `AnthropicClient`; tests use a fake that returns fixed replies (the "mock").
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Protocol

from copilot.limits import cost_usd
from copilot.store import Store
from copilot.tools import TOOLS, run_tool

MAX_TOOL_CALLS = 5
HISTORY_LIMIT = 12
SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "system.md").read_text(encoding="utf-8")


class ModelClient(Protocol):
    model: str

    def create(self, system: str, messages: list, tools: list) -> dict: ...


class AnthropicClient:
    """The real model. Needs ANTHROPIC_API_KEY. The SDK retries 429/5xx with backoff."""

    def __init__(self, model: str | None = None, max_tokens: int = 1024):
        import anthropic  # imported here so tests never need the key or the network

        self.model = model or os.environ.get("COPILOT_MODEL", "claude-sonnet-5-6")
        self.max_tokens = max_tokens
        self.client = anthropic.Anthropic(max_retries=3)

    def create(self, system: str, messages: list, tools: list) -> dict:
        r = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
            tools=tools,
        )
        return r.model_dump()


@dataclass
class TurnResult:
    text: str
    tool_calls: list = field(default_factory=list)  # [{"name", "input", "result"}]
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


def run_turn(model: ModelClient, store: Store, history: list, user_text: str,
             user: str = "owner", today: date | None = None) -> TurnResult:
    today = today or date.today()
    system = f"{SYSTEM_PROMPT}\n\nToday's date: {today.isoformat()}"
    messages = history[-HISTORY_LIMIT:] + [{"role": "user", "content": user_text}]
    result = TurnResult(text="")

    while True:
        resp = model.create(system, messages, TOOLS)
        usage = resp.get("usage") or {}
        result.input_tokens += usage.get("input_tokens", 0)
        result.output_tokens += usage.get("output_tokens", 0)

        content = resp["content"]
        tool_uses = [b for b in content if b.get("type") == "tool_use"]
        if resp.get("stop_reason") != "tool_use" or not tool_uses:
            result.text = "".join(b.get("text", "") for b in content if b.get("type") == "text").strip()
            break

        if len(result.tool_calls) + len(tool_uses) > MAX_TOOL_CALLS:
            result.text = "I stopped: this question needs too many steps. Please ask it in smaller parts."
            break

        messages.append({"role": "assistant", "content": content})
        tool_results = []
        for b in tool_uses:
            out = run_tool(store, b["name"], b.get("input") or {})
            result.tool_calls.append({"name": b["name"], "input": b.get("input") or {}, "result": out})
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": b["id"],
                "content": str(out),
                "is_error": "error" in out,
            })
        messages.append({"role": "user", "content": tool_results})

    result.cost_usd = cost_usd(getattr(model, "model", ""), result.input_tokens, result.output_tokens)
    store.record_run(user, getattr(model, "model", ""), result.input_tokens, result.output_tokens,
                     result.cost_usd, len(result.tool_calls))
    return result
