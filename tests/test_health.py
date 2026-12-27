from datetime import UTC, datetime

from partnerops.health import connectors, digest
from partnerops.oversight import agent


def run_oversight(program, log):
    agent.run_scripted(agent.Session(program, log, "2026-12-26"))


def test_health_flags_cross_system_gaps(program, log):
    run_oversight(program, log)
    result = digest.run_health(program, log, "2026-12-26")
    details = [i["detail"] for i in result["issues"]]
    assert result["systems"]["cross_system"] == "fail"
    assert any("M-203" in d and "stuck" in d for d in details)
    assert any("tidelane is high risk" in d and "no oversight-followup ticket" in d for d in details)
    assert not any("larkspire" in d and "no oversight-followup" in d for d in details)


def test_agreement_term_and_review(program, log):
    result = digest.run_health(program, log, "2026-12-26")
    details = [i["detail"] for i in result["issues"] if i["system"] == "agreements"]
    assert any("tidelane" in d and "term ends in 64 days" in d for d in details)
    assert any("tidelane" in d and "annual review overdue" in d for d in details)
    assert any("larkspire" in d and "in term through 2028-06-14" in d for d in details)


def test_missing_daily_run_fails(program, log):
    result = digest.run_health(program, log, "2026-12-26")
    assert any(i["check"] == "daily run" and i["level"] == "fail" for i in result["issues"])


def test_unreachable_system(program, log):
    snap = connectors.SystemSnapshot("ticketing", False, 0, error="timeout")
    from partnerops.health import checks
    assert checks.connectivity(snap, datetime.now(UTC))[0].level == "fail"


def test_digest_renders(program, log, tmp_path):
    run_oversight(program, log)
    md = digest.write_digest(digest.run_health(program, log, "2026-12-26"), tmp_path)
    text = md.read_text()
    assert text.startswith("# Systems health 2026-12-26") and "Cross-system" in text
