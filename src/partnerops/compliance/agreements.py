"""Load program agreements and map findings to the clauses and rules they touch.

Every finding the oversight agent records carries the agreement clause it relates to and the
regulation behind that clause, so a reviewer, a partner manager or an examiner can see why it
matters without looking it up. Regulatory references are cited for illustration, not advice.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

GROUP_LABELS = {"legal": "Legal", "bsa_aml": "BSA/AML", "compliance": "Compliance", "operations": "Operations"}

# (area, finding title) -> agreement clauses
OBLIGATION_MAP: dict[tuple[str, str], list[str]] = {
    ("website", "Required disclosure missing"): ["3.2"],
    ("website", "Prohibited marketing claim"): ["3.2"],
    ("website", "Website changed since last review"): ["3.2"],
    ("website", "Text aimed at automated reviewers"): ["3.2"],
    ("website", "Advertised rate differs from approved rate sheet"): ["3.4"],
    ("website", "Rate advertised without an approved rate sheet"): ["3.4"],
    ("sla", "Availability below SLA"): ["6.1"],
    ("sla", "API latency above target"): ["6.1"],
    ("sla", "Slow incident acknowledgement"): ["6.1"],
    ("sla", "SLA metrics missing"): ["6.1", "8.1"],
    ("tickets", "Complaint past response window"): ["5.1"],
    ("tickets", "Possible Regulation E error claim"): ["5.2"],
    ("tickets", "Open high-priority incident"): ["6.1"],
    ("tickets", "Aged ticket"): ["5.1"],
    ("deposits", "Amount mismatch"): ["6.3"],
    ("deposits", "Partner-reported deposit not on ledger"): ["6.3"],
    ("deposits", "Ledger entry the partner did not report"): ["6.3", "8.4"],
    ("deposits", "Unexplained daily variance"): ["6.3"],
    ("deposits", "No deposit activity reported"): ["6.3"],
    ("bsa_aml", "Monitoring alert past 30 days"): ["4.4"],
    ("bsa_aml", "Unusual activity not referred to the Bank"): ["4.4", "4.1"],
    ("bsa_aml", "OFAC potential match not escalated"): ["4.3"],
    ("bsa_aml", "OFAC potential match open"): ["4.3"],
    ("bsa_aml", "CIP exception nearing 30 days"): ["4.2"],
    ("bsa_aml", "CIP exception past 30 days"): ["4.2"],
}


@dataclass(frozen=True)
class Clause:
    id: str
    group: str
    title: str
    text: str
    regs: list[str]


class Agreements:
    def __init__(self, raw: dict) -> None:
        self.name = raw["template"]["name"]
        self.clauses = {s["id"]: Clause(s["id"], s["group"], s["title"], s["text"], s["regs"])
                        for s in raw["template"]["sections"]}
        self.regulations = raw["regulations"]
        self.partners = raw["partners"]

    def partner(self, partner_id: str) -> dict:
        return self.partners.get(partner_id, {})

    def reg_names(self, clause: Clause) -> list[str]:
        return [self.regulations[r]["name"] for r in clause.regs]

    def obligations_for(self, area: str, title: str) -> list[dict]:
        out = []
        for cid in OBLIGATION_MAP.get((area, title), []):
            c = self.clauses[cid]
            out.append({"clause": cid, "title": c.title, "group": GROUP_LABELS[c.group],
                        "regs": self.reg_names(c)})
        return out

    def by_group(self) -> dict[str, list[Clause]]:
        groups: dict[str, list[Clause]] = {}
        for c in self.clauses.values():
            groups.setdefault(GROUP_LABELS[c.group], []).append(c)
        return groups

    def status(self, partner_id: str, today: date) -> list[tuple[str, str]]:
        """(level, detail) items about the agreement itself: term end and annual review."""
        p = self.partner(partner_id)
        if not p:
            return [("fail", "no program agreement on file")]
        out = []
        end = date.fromisoformat(p.get("renewed_through") or p["term_ends"])
        days = (end - today).days
        if days < 0:
            out.append(("fail", f"{p['agreement_id']} term ended {end.isoformat()} with no renewal on file"))
        elif days <= 90:
            out.append(("warn", f"{p['agreement_id']} term ends in {days} days ({end.isoformat()})"))
        since = (today - date.fromisoformat(p["last_annual_review"])).days
        if since > 365:
            out.append(("warn", f"{p['agreement_id']} annual review overdue (last {p['last_annual_review']})"))
        return out or [("ok", f"{p['agreement_id']} in term through {end.isoformat()}, review current")]


def load_agreements(data_dir: Path) -> Agreements:
    return Agreements(yaml.safe_load((Path(data_dir) / "program_agreements.yaml").read_text()))
