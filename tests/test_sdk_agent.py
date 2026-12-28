"""The Agent SDK planner's controls, tested offline: no key, no network."""
import asyncio
import json

import pytest

pytest.importorskip("claude_agent_sdk")

from partnerops.oversight import agent, sdk_agent  # noqa: E402
from partnerops.oversight.sdk_agent import WRITE_TOOL, Guardrails, mcp_name  # noqa: E402


def run(coro):
    return asyncio.run(coro)


def pre(guards, tool, args=None):
    return run(guards.pre_tool_use({"tool_name": tool, "tool_input": args or {}}, "tu_1", None))


def test_rehearsal_writes_every_record_through_hooks(program, log):
    s = agent.Session(program, log, "2026-12-26")
    closing, guards = run(sdk_agent.rehearse(s))
    assert set(s.records) == {p.id for p in program.partners}
    assert s.records["larkspire"]["status"] == "pending_review"
    assert "Waiting on human review" in closing
    assert guards.verify() and log.verify()[0]
    # every tool call has a pre and a post event, plus one stop per subagent
    pres = [e for e in guards.audit if e["event"] == "pre"]
    assert all(e["decision"] == "allow" for e in pres)
    assert len([e for e in guards.audit if e["event"] == "subagent_stop"]) == len(program.partners)


def test_rehearsal_matches_scripted_planner(program, log, tmp_path):
    from partnerops.store import OversightLog

    a = agent.Session(program, log, "2026-12-26")
    agent.run_scripted(a)
    b = agent.Session(program, OversightLog(tmp_path / "b.sqlite3"), "2026-12-26")
    run(sdk_agent.rehearse(b))
    for pid in a.records:
        assert a.records[pid]["risk"] == b.records[pid]["risk"]


@pytest.mark.parametrize("tool", ["Bash", "Write", "Edit", "WebFetch", "Read", "mcp__other__delete_all"])
def test_tools_off_the_allowlist_are_denied(program, log, tool):
    out = pre(Guardrails(agent.Session(program, log, "2026-12-26")), tool)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "allowlist" in out["hookSpecificOutput"]["permissionDecisionReason"]


def test_read_tools_are_allowed(program, log):
    g = Guardrails(agent.Session(program, log, "2026-12-26"))
    assert pre(g, mcp_name("check_website"), {"partner_id": "tidelane"}) == {}
    assert pre(g, "Agent", {"subagent_type": "partner-reviewer"}) == {}


@pytest.mark.parametrize("text", ["Customer SSN 123-45-6789 is on the alert.",
                                  "Move funds to account 000123456789 today."])
def test_record_writes_with_sensitive_data_are_denied(program, log, text):
    g = Guardrails(agent.Session(program, log, "2026-12-26"))
    out = pre(g, mcp_name(WRITE_TOOL), {"partner_id": "tidelane", "summary": text, "follow_ups": []})
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_one_record_per_partner_per_run(program, log):
    g = Guardrails(agent.Session(program, log, "2026-12-26"))
    args = {"partner_id": "tidelane", "summary": "Clean.", "follow_ups": []}
    assert pre(g, mcp_name(WRITE_TOOL), args) == {}
    assert pre(g, mcp_name(WRITE_TOOL), args)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_website_injection_gets_a_data_reminder(program, log):
    s = agent.Session(program, log, "2026-12-26")
    g = Guardrails(s)
    handlers = {n: h for n, _, _, h in sdk_agent.tool_specs(s)}
    hits = []
    for p in program.partners:
        out = run(handlers["check_website"]({"partner_id": p.id}))
        post = run(g.post_tool_use({"tool_name": mcp_name("check_website"), "tool_response": out}, None, None))
        hits.append(bool(post))
    assert any(hits), "the demo data plants one injection attempt"


def test_audit_chain_detects_tampering(program, log):
    g = Guardrails(agent.Session(program, log, "2026-12-26"))
    pre(g, mcp_name("list_partners"))
    pre(g, "Bash", {"command": "rm -rf /"})
    assert g.verify()
    g.audit[1]["decision"] = "allow"
    assert not g.verify()


def test_handlers_surface_tool_errors(program, log):
    s = agent.Session(program, log, "2026-12-26")
    handlers = {n: h for n, _, _, h in sdk_agent.tool_specs(s)}
    out = run(handlers["score_risk"]({"partner_id": "larkspire"}))
    assert out["is_error"] and "run these checks first" in out["content"][0]["text"]
    out = run(handlers["list_partners"]({}))
    assert not out["is_error"] and len(json.loads(out["content"][0]["text"])) == len(program.partners)


def test_options_lock_the_agent_down(program, log):
    s = agent.Session(program, log, "2026-12-26")
    opts = sdk_agent.build_options(s, Guardrails(s))
    assert opts.tools == ["Agent"]
    assert opts.permission_mode == "dontAsk"
    assert opts.setting_sources == []
    assert opts.max_budget_usd == sdk_agent.MAX_BUDGET_USD
    assert opts.hooks["PreToolUse"][0].on_failure == "block"
    assert set(opts.allowed_tools) == sdk_agent.ALLOWED_TOOLS
    reviewer = opts.agents[sdk_agent.SUBAGENT]
    assert mcp_name(WRITE_TOOL) in reviewer.tools and "Bash" not in reviewer.tools
