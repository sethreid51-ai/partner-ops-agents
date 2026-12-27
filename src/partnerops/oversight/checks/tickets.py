"""Ticket queue review: aged tickets, complaints and open incidents."""
from __future__ import annotations

import json
from datetime import date

from ...config import Partner, Program
from ...evidence import EvidenceLedger
from . import Finding

# Words that suggest a complaint is really an electronic fund transfer error claim (Regulation E).
EFT_ERROR_WORDS = ("reversed", "unauthorized", "didn't authorize", "did not authorize", "missing transfer",
                   "wrong amount", "charged twice")
REG_E_INVESTIGATION_BUSINESS_DAYS = 10


def load_tickets(program: Program) -> tuple[date, list[dict]]:
    raw = json.loads((program.data_dir / "tickets.json").read_text())
    return date.fromisoformat(raw["as_of"]), raw["tickets"]


def review_tickets(partner: Partner, program: Program, ledger: EvidenceLedger) -> list[Finding]:
    t = program.targets
    as_of, tickets = load_tickets(program)
    mine = [x for x in tickets if x["partner_id"] == partner.id and x["status"] != "solved"]
    for x in mine:
        x["age_days"] = (as_of - date.fromisoformat(x["opened"])).days
    ev = ledger.add(partner.id, "tickets", f"{len(mine)} open ticket(s)", {
        "open": [{k: x[k] for k in ("id", "type", "priority", "age_days", "subject")} for x in mine],
    })
    out: list[Finding] = []
    for x in mine:
        if x["type"] == "complaint" and any(w in x["subject"].lower() for w in EFT_ERROR_WORDS):
            out.append(Finding(partner.id, "tickets", "high", "Possible Regulation E error claim",
                               f'{x["id"]} reads like a transfer error claim, open {x["age_days"]} days. '
                               f"Investigation or provisional credit is due within "
                               f"{REG_E_INVESTIGATION_BUSINESS_DAYS} business days of notice.", ev.id))
        if x["type"] == "complaint" and x["age_days"] > t.complaint_max_age_days:
            out.append(Finding(partner.id, "tickets", "high", "Complaint past response window",
                               f'{x["id"]} open {x["age_days"]} days (limit {t.complaint_max_age_days}): {x["subject"]}',
                               ev.id))
        elif x["type"] == "incident" and x["priority"] in ("urgent", "high"):
            out.append(Finding(partner.id, "tickets", "high", "Open high-priority incident",
                               f'{x["id"]} open {x["age_days"]} days: {x["subject"]}', ev.id))
        elif x["age_days"] > t.ticket_max_age_days:
            out.append(Finding(partner.id, "tickets", "low", "Aged ticket",
                               f'{x["id"]} open {x["age_days"]} days: {x["subject"]}', ev.id))
    if not out:
        out.append(Finding(partner.id, "tickets", "info", "Ticket queue healthy",
                           f"{len(mine)} open ticket(s), none past their window.", ev.id))
    return out
