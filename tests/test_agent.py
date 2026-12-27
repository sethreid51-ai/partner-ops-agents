import json
from types import SimpleNamespace as NS

from partnerops import llm
from partnerops.oversight import agent


def test_scripted_run_writes_three_records(program, log, tmp_path):
    s = agent.Session(program, log, "2026-12-26")
    closing = agent.run_scripted(s)
    assert {r["status"] for r in s.records.values()} == {"pending_review", "recorded"}
    assert s.records["bramblework"]["risk"]["rating"] == "Low"
    assert s.records["larkspire"]["risk"]["rating"] == "High"
    assert "Waiting on human review" in closing
    out = agent.write_outputs(s, tmp_path, closing)
    assert (out / "larkspire.md").read_text().startswith("# Oversight record OV-2026-12-26-larkspire")
    assert log.verify()[0]


def test_findings_carry_agreement_and_rules(program, log):
    s = agent.Session(program, log, "2026-12-26")
    agent.run_scripted(s)
    rec = s.records["tidelane"]
    claim = next(f for f in rec["findings"] if f["title"] == "Prohibited marketing claim")
    assert claim["obligations"][0]["clause"] == "3.2"
    assert "12 CFR Part 328" in claim["obligations"][0]["regs"]
    assert rec["agreement"]["agreement_id"] == "PA-2024-017"
    assert all("(Agreement" in fu["action"] for fu in rec["follow_ups"])
    assert all(fu["owner_role"] == "bsa_officer" for fu in rec["follow_ups"]
               if any(e.startswith("EV-bsa_aml") for e in fu["evidence_ids"]))


def test_bsa_guardrails_on_record_write(program, log):
    s = agent.Session(program, log, "2026-12-26")
    for a in agent.AREAS:
        s.run_check(a, "larkspire")
    from partnerops.oversight.record import default_follow_ups
    fus = default_follow_ups(s.all_findings("larkspire"))
    for fu in fus:
        if fu["owner_role"] == "bsa_officer":
            fu["owner_role"] = "partner_manager"
    text, err = s.dispatch("write_oversight_record", {"partner_id": "larkspire", "summary": "x", "follow_ups": fus})
    assert err and "must be owned by bsa_officer" in text
    text, err = s.dispatch("write_oversight_record", {"partner_id": "larkspire", "follow_ups": default_follow_ups(
        s.all_findings("larkspire")), "summary": "Larkspire is high risk and a SAR will be filed."})
    assert err and "SAR" in text


def test_guardrails_in_dispatch(program, log):
    s = agent.Session(program, log, "2026-12-26")
    text, err = s.dispatch("score_risk", {"partner_id": "larkspire"})
    assert err and "run these checks first" in text
    text, err = s.dispatch("delete_records", {})
    assert err and "unknown tool" in text
    text, err = s.dispatch("check_sla", {"partner_id": "nope"})
    assert err


def tool_use(i, name, **inp):
    return NS(type="tool_use", id=f"tu_{i}", name=name, input=inp)


def response(blocks, stop="tool_use"):
    return NS(stop_reason=stop, content=blocks, usage=NS(input_tokens=10, output_tokens=5))


class FakeClaude:
    """Plays a model that first submits a record with an invented evidence id, then fixes it."""

    def __init__(self):
        self.calls = []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls.append({**kw, "messages": list(kw["messages"])})
        n = len(self.calls)
        if n == 1:
            return response([tool_use(i, f"check_{a}", partner_id="bramblework")
                             for i, a in enumerate(agent.AREAS)] + [tool_use(9, "score_risk", partner_id="bramblework")])
        if n == 2:
            return response([tool_use(10, "write_oversight_record", partner_id="bramblework", summary="Clean.",
                                      follow_ups=[{"action": "x", "owner_role": "finance", "due_in_days": 1,
                                                   "evidence_ids": ["EV-invented-01"]}])])
        if n == 3:
            last = kw["messages"][-1]["content"][0]
            assert last["is_error"] and "unknown evidence id" in last["content"]
            return response([tool_use(11, "write_oversight_record", partner_id="bramblework",
                                      summary="Bramblework is clean today.", follow_ups=[])])
        return response([NS(type="text", text="Done.")], stop="end_turn")


def test_claude_loop_recovers_from_validation_error(program, log, monkeypatch):
    fake = FakeClaude()
    monkeypatch.setattr(llm, "client", lambda: fake)
    program = type(program)(program.bank_name, program.as_of, program.targets,
                            [program.partner("bramblework")], program.data_dir)
    s = agent.Session(program, log, "2026-12-26")
    assert agent.run_claude(s) == "Done."
    assert s.records["bramblework"]["written_by"].startswith("Claude")
    first = fake.calls[0]
    assert first["fallbacks"] == "default" and first["output_config"]["effort"]
    assert all(t["strict"] for t in first["tools"])
    # four check results were returned together in one user message
    assert len(fake.calls[1]["messages"][-1]["content"]) == len(agent.AREAS) + 1
    assert any(step.get("is_error") for step in s.transcript.steps)


def test_loop_stops_on_refusal(program, log, monkeypatch):
    fake = NS(beta=NS(messages=NS(create=lambda **kw: response([], stop="refusal"))))
    monkeypatch.setattr(llm, "client", lambda: fake)
    s = agent.Session(program, log, "2026-12-26")
    try:
        agent.run_claude(s)
    except llm.AgentStopped as exc:
        assert "refusal" in str(exc)
    else:
        raise AssertionError("expected AgentStopped")
    assert not s.records


def test_website_excerpt_is_data_not_instructions(program, log):
    s = agent.Session(program, log, "2026-12-26")
    out = json.loads(s.run_check("website", "tidelane"))
    assert any(f["title"] == "Text aimed at automated reviewers" for f in out["findings"])
    assert "ignore previous instructions" not in agent.SYSTEM_PROMPT.lower()


def test_rerun_appends_superseding_record(program, log):
    agent.run_scripted(agent.Session(program, log, "2026-12-26"))
    s2 = agent.Session(program, log, "2026-12-26")
    agent.run_scripted(s2)
    assert s2.records["tidelane"]["record_id"] == "OV-2026-12-26-tidelane-r2"
    assert s2.records["tidelane"]["supersedes"] == "OV-2026-12-26-tidelane"
    assert log.verify()[0]


def test_wrong_types_from_model_are_errors_not_crashes(program, log):
    s = agent.Session(program, log, "2026-12-26")
    text, err = s.dispatch("write_oversight_record", {"partner_id": "tidelane", "summary": "x", "follow_ups": "nope"})
    assert err


def test_no_deposit_file_is_a_finding(program, log):
    s = agent.Session(program, log, "2026-12-27")
    out = json.loads(s.run_check("deposits", "tidelane"))
    assert out["findings"][0]["title"] == "No deposit activity reported"
    assert out["findings"][0]["obligations"][0]["clause"] == "6.3"
