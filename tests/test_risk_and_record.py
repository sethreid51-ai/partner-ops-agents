from partnerops.oversight import risk
from partnerops.oversight.checks import Finding
from partnerops.oversight.record import default_follow_ups, validate_submission


def f(sev, pid="larkspire", ev="EV-x"):
    return Finding(pid, "sla", sev, f"t-{sev}", "d", ev)


def test_score_scale_and_ratings():
    assert risk.score([f("info")], "2")["rating"] == "Low"
    assert risk.score([f("high")], "2")["rating"] == "Moderate"
    assert risk.score([f("high"), f("high"), f("high")], "2")["rating"] == "High"
    assert risk.score([f("critical")], "3")["requires_human_review"] is True


def test_tier_one_weighs_more():
    fs = [f("high"), f("medium")]
    assert risk.score(fs, "1")["score"] > risk.score(fs, "2")["score"] > risk.score(fs, "3")["score"]


def test_score_never_reaches_100():
    assert risk.score([f("critical")] * 20, "1")["score"] < 100


def test_validation_requires_follow_up_for_high(ledger):
    ev = ledger.add("larkspire", "sla", "s", {})
    findings = [f("high", ev=ev.id)]
    bad = validate_submission("larkspire", {"summary": "x", "follow_ups": []}, findings, ledger)
    assert not bad.ok and "has no follow-up" in bad.errors[0]
    good = validate_submission("larkspire", {"summary": "x", "follow_ups": [
        {"action": "a", "owner_role": "partner_manager", "due_in_days": 2, "evidence_ids": [ev.id]}]}, findings, ledger)
    assert good.ok


def test_validation_rejects_invented_and_foreign_evidence(ledger):
    mine = ledger.add("larkspire", "sla", "s", {})
    other = ledger.add("tidelane", "sla", "s", {})
    sub = {"summary": "x", "follow_ups": [
        {"action": "a", "owner_role": "finance", "due_in_days": 1, "evidence_ids": ["EV-made-up-99"]},
        {"action": "b", "owner_role": "finance", "due_in_days": 1, "evidence_ids": [other.id]},
        {"action": "c", "owner_role": "ceo", "due_in_days": 1, "evidence_ids": [mine.id]}]}
    errors = " ".join(validate_submission("larkspire", sub, [], ledger).errors)
    assert "unknown evidence id EV-made-up-99" in errors
    assert "from another partner" in errors
    assert "owner_role" in errors


def test_default_follow_ups_dedupe():
    fs = [Finding("k", "deposits", "high", "Amount mismatch", "", "EV-1")] * 3
    assert len(default_follow_ups(fs)) == 1
