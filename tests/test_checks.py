from partnerops.oversight.checks import bsa_aml, deposits, sla, tickets, website


def titles(findings):
    return {f.title for f in findings}


def test_website_flags_disclosure_claim_and_injection(program, ledger):
    found = website.review_website(program.partner("tidelane"), program, ledger)
    assert {"Required disclosure missing", "Prohibited marketing claim",
            "Text aimed at automated reviewers", "Website changed since last review"} <= titles(found)
    assert next(f for f in found if f.title == "Prohibited marketing claim").severity == "critical"


def test_website_clean_partner(program, ledger):
    found = website.review_website(program.partner("bramblework"), program, ledger)
    assert titles(found) == {"Website review clean"}


def test_advertised_rate_checked_against_rate_sheet(program, ledger):
    found = website.review_website(program.partner("larkspire"), program, ledger, approved_apy=4.00)
    assert titles(found) == {"Advertised rate differs from approved rate sheet"}
    assert website.review_website(program.partner("larkspire"), program, ledger, approved_apy=4.10)[0].severity == "info"


def test_reg_e_error_claim_spotted(program, ledger):
    found = tickets.review_tickets(program.partner("tidelane"), program, ledger)
    assert "Possible Regulation E error claim" in titles(found)


def test_bsa_aml_timelines(program, ledger):
    k = bsa_aml.review_bsa_aml(program.partner("larkspire"), program, ledger, {})
    assert {"Monitoring alert past 30 days", "Unusual activity not referred to the Bank"} <= titles(k)
    t = bsa_aml.review_bsa_aml(program.partner("tidelane"), program, ledger, {})
    assert {"OFAC potential match not escalated", "CIP exception nearing 30 days"} == titles(t)
    assert titles(bsa_aml.review_bsa_aml(program.partner("bramblework"), program, ledger, {})) == {"BSA/AML queue current"}
    assert ledger.get(k[0].evidence_id).data["confidential"].startswith("BSA")


def test_business_days():
    from datetime import date
    assert bsa_aml.business_days_between(date(2026, 12, 18), date(2026, 12, 26)) == 5


def test_sla_breaches(program, ledger):
    found = sla.review_sla(program.partner("larkspire"), program, ledger)
    assert titles(found) == {"Availability below SLA", "API latency above target", "Slow incident acknowledgement"}
    assert "about 82 minutes" in next(f.detail for f in found if f.title == "Availability below SLA")


def test_tickets_complaint_and_incident(program, ledger):
    assert "Complaint past response window" in titles(tickets.review_tickets(program.partner("tidelane"), program, ledger))
    assert "Open high-priority incident" in titles(tickets.review_tickets(program.partner("larkspire"), program, ledger))
    assert titles(tickets.review_tickets(program.partner("bramblework"), program, ledger)) == {"Ticket queue healthy"}


def test_deposit_reconciliation(program, ledger):
    src = deposits.CsvDepositSource(program)
    found = deposits.reconcile(program.partner("larkspire"), program, ledger, src, "2026-12-26")
    assert titles(found) == {"Amount mismatch", "Partner-reported deposit not on ledger",
                             "Ledger entry the partner did not report"}
    ev = ledger.get(found[0].evidence_id).data
    assert ev["mismatched"] == [{"txn_id": "KS-55211", "partner_usd": "2500.00", "bank_usd": "1250.00"}]
    assert ev["missing_at_bank"] == ["KS-55213"] and ev["unexpected_at_bank"] == ["KS-55299"]
    assert ev["variance_usd"] == "1920.00"


def test_deposits_reconciled(program, ledger):
    src = deposits.CsvDepositSource(program)
    found = deposits.reconcile(program.partner("tidelane"), program, ledger, src, "2026-12-26")
    assert titles(found) == {"Deposits reconciled"}
