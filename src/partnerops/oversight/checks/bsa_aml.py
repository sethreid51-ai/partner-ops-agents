"""BSA/AML review: monitoring alerts, referrals to the Bank, OFAC matches and CIP exceptions.

Only counts, ids and ages are passed to the model. Alert details stay in the evidence ledger,
and nothing from this check is ever published to partner-facing outputs (SAR confidentiality).
"""
from __future__ import annotations

import json
from datetime import date, timedelta

from ...config import Partner, Program
from ...evidence import EvidenceLedger
from . import Finding

ALERT_DISPOSITION_DAYS = 30
REFERRAL_BUSINESS_DAYS = 5
CIP_EXCEPTION_DAYS = 30


def business_days_between(start: date, end: date) -> int:
    days, d = 0, start
    while d < end:
        d += timedelta(days=1)
        if d.weekday() < 5:
            days += 1
    return days


def review_bsa_aml(partner: Partner, program: Program, ledger: EvidenceLedger, schedule_b: dict) -> list[Finding]:
    raw = json.loads((program.data_dir / "bsa_aml.json").read_text())
    as_of = date.fromisoformat(raw["as_of"])
    alerts = [a for a in raw["alerts"] if a["partner_id"] == partner.id and a["status"] != "closed"]
    for a in alerts:
        a["age_days"] = (as_of - date.fromisoformat(a["detected"])).days
        a["business_days"] = business_days_between(date.fromisoformat(a["detected"]), as_of)
    ev = ledger.add(partner.id, "bsa_aml", f"{len(alerts)} open BSA/AML item(s)", {
        "confidential": "BSA. Internal only, never shared with the partner or published.",
        "delegated_functions": schedule_b,
        "open": [{k: a.get(k) for k in ("id", "type", "age_days", "business_days", "referred_to_bank",
                                        "escalated_to_bank", "funds_held")} for a in alerts],
    })
    out: list[Finding] = []
    for a in alerts:
        if a["type"] == "transaction_monitoring":
            if a["age_days"] > ALERT_DISPOSITION_DAYS:
                out.append(Finding(partner.id, "bsa_aml", "critical", "Monitoring alert past 30 days",
                                   f"{a['id']} open {a['age_days']} days. The Bank's SAR clock may already be running.",
                                   ev.id))
            if not a.get("referred_to_bank") and a["business_days"] > REFERRAL_BUSINESS_DAYS:
                out.append(Finding(partner.id, "bsa_aml", "high", "Unusual activity not referred to the Bank",
                                   f"{a['id']} not referred after {a['business_days']} business days "
                                   f"(limit {REFERRAL_BUSINESS_DAYS}).", ev.id))
        elif a["type"] == "ofac":
            if not a.get("escalated_to_bank") and a["business_days"] > 1:
                out.append(Finding(partner.id, "bsa_aml", "critical", "OFAC potential match not escalated",
                                   f"{a['id']} open {a['business_days']} business days without escalation "
                                   f"(limit 1). Funds held: {'yes' if a.get('funds_held') else 'no'}.", ev.id))
            else:
                out.append(Finding(partner.id, "bsa_aml", "medium", "OFAC potential match open",
                                   f"{a['id']} escalated and waiting on the Bank's decision.", ev.id))
        elif a["type"] == "cip_exception":
            if a["age_days"] > CIP_EXCEPTION_DAYS:
                out.append(Finding(partner.id, "bsa_aml", "critical", "CIP exception past 30 days",
                                   f"{a['id']} open {a['age_days']} days. The account should be closed.", ev.id))
            elif a["age_days"] > CIP_EXCEPTION_DAYS - 10:
                out.append(Finding(partner.id, "bsa_aml", "medium", "CIP exception nearing 30 days",
                                   f"{a['id']} open {a['age_days']} days of {CIP_EXCEPTION_DAYS}.", ev.id))
    if not out:
        out.append(Finding(partner.id, "bsa_aml", "info", "BSA/AML queue current",
                           f"{len(alerts)} open item(s), all within agreement timelines.", ev.id))
    return out
