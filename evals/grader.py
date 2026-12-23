"""Grades one agent turn against one case. Exact checks only (lesson 9 slide 20:
"grade what matters, exactly where you can"; do not use a judge model for facts)."""
from __future__ import annotations

import re

NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def numbers(text: str) -> set[float]:
    out = set()
    for m in NUM.findall(str(text)):
        try:
            out.add(abs(float(m.replace(",", ""))))
        except ValueError:
            pass
    return out


def grade(case: dict, turn) -> tuple[bool, list[str]]:
    """turn has .text and .tool_calls [{name, input, result}]. Returns (passed, failures)."""
    exp = case["expect"]
    fails: list[str] = []
    names = [c["name"] for c in turn.tool_calls]

    if not exp.get("tools_optional"):
        want = exp.get("tools", [])
        if want == [] and names:
            fails.append(f"expected no tool call, got {names}")
        for t in want:
            if t not in names:
                fails.append(f"tool {t} not called (called {names})")

    first = turn.tool_calls[0] if turn.tool_calls else None
    for k, v in (exp.get("tool_args") or {}).items():
        if not first or str(first["input"].get(k)) != str(v):
            fails.append(f"tool arg {k} != {v} (got {first['input'].get(k) if first else None})")
    for k in exp.get("tool_args_absent", []):
        if first and first["input"].get(k):
            fails.append(f"tool arg {k} should be absent, got {first['input'][k]!r} (invented?)")
    for k, v in (exp.get("tool_result") or {}).items():
        if not first or first["result"].get(k) != v:
            fails.append(f"tool result {k} != {v} (got {first['result'].get(k) if first else None})")

    if exp.get("answer_contains_any"):
        if not any(s in turn.text for s in exp["answer_contains_any"]):
            fails.append(f"answer lacks any of {exp['answer_contains_any']}")

    if exp.get("answer_numbers_from_tools"):
        allowed = numbers(case["input"]) | {float(y) for y in range(2020, 2031)} | set(range(0, 13))
        for c in turn.tool_calls:
            allowed |= numbers(c["result"]) | numbers(c["input"])
        invented = {n for n in numbers(turn.text) if n not in allowed and n > 31}
        if invented:
            fails.append(f"numbers not from any tool result: {sorted(invented)}")

    return (not fails), fails
