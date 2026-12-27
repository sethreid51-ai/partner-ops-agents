"""Thin wrapper around the Claude Messages API: a manual tool-use loop with guardrails.

A manual loop (not the SDK tool runner) is used on purpose: every tool call passes through
`dispatch`, which enforces read-only tools, validates writes and logs each step for audit.
"""
from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass, field

MODEL = os.environ.get("PARTNEROPS_MODEL", "claude-opus-5-6")
EFFORT = os.environ.get("PARTNEROPS_EFFORT", "medium")
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AgentStopped(RuntimeError):
    """The model stopped for a reason other than finishing (refusal, max_tokens, ...)."""


@dataclass
class Transcript:
    steps: list[dict] = field(default_factory=list)

    def log(self, **kw) -> None:
        self.steps.append(kw)


def have_credentials() -> bool:
    from pathlib import Path

    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or os.environ.get("ANTHROPIC_PROFILE") or (Path.home() / ".config" / "anthropic").is_dir())


def client():
    import anthropic  # imported lazily so offline demo mode needs no network or key

    return anthropic.Anthropic()


def run_tool_loop(system: str, user: str, tools: list[dict], dispatch: Callable[[str, dict], tuple[str, bool]],
                  transcript: Transcript, max_turns: int = 40, max_tokens: int = 16000) -> str:
    """Run Claude with tools until it finishes. `dispatch(name, input) -> (result_text, is_error)`."""
    c = client()
    messages: list[dict] = [{"role": "user", "content": user}]
    schema_retries = 0
    for turn in range(max_turns):
        response = c.beta.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            tools=tools,
            messages=messages,
            output_config={"effort": EFFORT},
            betas=[FALLBACK_BETA],
            fallbacks="default",  # on a policy decline, the API re-runs on a fallback model
        )
        transcript.log(turn=turn, stop_reason=response.stop_reason,
                       usage={"input": response.usage.input_tokens, "output": response.usage.output_tokens})
        if response.stop_reason == "end_turn":
            return "".join(b.text for b in response.content if b.type == "text")
        if response.stop_reason == "schema_enforcement_failed" and schema_retries < 2:
            schema_retries += 1  # discard the response and run none of its calls
            continue
        if response.stop_reason != "tool_use":
            raise AgentStopped(f"model stopped early: {response.stop_reason}")

        # Append-only history: the assistant turn goes back exactly as received.
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            text, is_error = dispatch(block.name, dict(block.input))  # the caller logs each call
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": text, "is_error": is_error})
        messages.append({"role": "user", "content": results})  # all results in one message
    raise AgentStopped(f"hit max_turns={max_turns}")


def structured_call(system: str, user: str, schema: dict, max_tokens: int = 8000) -> dict:
    """One call that must return JSON matching `schema` (structured outputs)."""
    response = client().beta.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )
    if response.stop_reason != "end_turn":
        raise AgentStopped(f"model stopped early: {response.stop_reason}")
    return json.loads("".join(b.text for b in response.content if b.type == "text"))


def strict_tool(name: str, description: str, properties: dict, required: list[str] | None = None) -> dict:
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": required if required is not None else list(properties),
            "additionalProperties": False,
        },
    }
