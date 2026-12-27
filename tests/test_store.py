def test_chain_detects_tampering(log):
    for i in range(3):
        log.append(f"R{i}", "oversight", "p", "2026-12-26", "recorded", {"i": i})
    assert log.verify() == (True, None)
    log.db.execute("UPDATE records SET body='{\"i\": 99}' WHERE record_id='R1'")
    log.db.commit()
    assert log.verify() == (False, 2)


def test_review_appends_not_edits(log):
    log.append("OV-1", "oversight", "p", "2026-12-26", "pending_review", {"x": 1})
    log.append("RV-1", "review", "p", "2026-12-26", "approved", {"target": "OV-1", "decision": "approved"})
    assert log.get("OV-1")["status"] == "pending_review"   # original row untouched
    assert log.review_status("OV-1") == "approved"
    assert log.verify()[0]
