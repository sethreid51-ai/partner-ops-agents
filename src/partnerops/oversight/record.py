"""Oversight record: validation of what the agent submits, plus rendering."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..evidence import EvidenceLedger
from .checks import Finding

FOLLOW_UP_OWNERS = ["partner", "partner_manager", "compliance", "bsa_officer", "legal", "operations",
                    "engineering", "finance"]

# Deterministic follow-ups, used by the offline planner and as a reference in tests.
DEFAULT_ACTIONS = {
    ("website", "Prohibited marketing claim"): ("Have the partner remove the claim and send the corrected page for review", "compliance", 2),
    ("website", "Required disclosure missing"): ("Have the partner restore the bank disclosure on every product page", "compliance", 2),
    ("website", "Text aimed at automated reviewers"): ("Ask the partner who added hidden reviewer instructions and remove them", "partner_manager", 5),
    ("website", "Website changed since last review"): ("Review the changed copy and update the approved snapshot", "compliance", 5),
    ("sla", "Availability below SLA"): ("Request an RCA and a remediation plan; assess SLA credits", "partner_manager", 5),
    ("sla", "API latency above target"): ("Open a performance review with partner engineering", "engineering", 10),
    ("sla", "Slow incident acknowledgement"): ("Re-confirm the partner's on-call path and escalation contacts", "partner_manager", 5),
    ("tickets", "Complaint past response window"): ("Escalate the complaint and log it in the complaint register", "compliance", 1),
    ("tickets", "Open high-priority incident"): ("Get an ETA and customer impact count from the partner", "operations", 1),
    ("tickets", "Aged ticket"): ("Nudge the partner to close out the aged ticket", "partner_manager", 5),
    ("deposits", "Amount mismatch"): ("Investigate the break with the partner and post a correcting entry if needed", "finance", 1),
    ("deposits", "Partner-reported deposit not on ledger"): ("Trace the missing deposit through settlement", "operations", 1),
    ("deposits", "Ledger entry the partner did not report"): ("Confirm the entry with the partner's ledger team", "finance", 2),
    ("deposits", "Unexplained daily variance"): ("Investigate the variance before end-of-day close", "finance", 1),
    ("website", "Advertised rate differs from approved rate sheet"): ("Have the partner correct the advertised APY to the approved rate sheet", "compliance", 1),
    ("website", "Rate advertised without an approved rate sheet"): ("Have the partner pull the rate until one is approved", "compliance", 1),
    ("tickets", "Possible Regulation E error claim"): ("Open a Regulation E error investigation and track the provisional credit date", "compliance", 1),
    ("bsa_aml", "Monitoring alert past 30 days"): ("Escalate the aged alert to the BSA Officer for a SAR decision", "bsa_officer", 1),
    ("bsa_aml", "Unusual activity not referred to the Bank"): ("Get the referral from the partner and log the detection date", "bsa_officer", 1),
    ("bsa_aml", "OFAC potential match not escalated"): ("Take the potential match to the BSA Officer today and keep funds held", "bsa_officer", 0),
    ("bsa_aml", "CIP exception past 30 days"): ("Close the account per the CIP procedure", "bsa_officer", 1),
    ("bsa_aml", "CIP exception nearing 30 days"): ("Confirm the partner will resolve the CIP exception before day 30", "bsa_officer", 3),
    ("bsa_aml", "OFAC potential match open"): ("Track the BSA Officer's decision on the potential match", "bsa_officer", 1),
}


def default_follow_ups(findings: list[Finding]) -> list[dict]:
    seen, out = set(), []
    for f in findings:
        key = (f.area, f.title)
        if key in DEFAULT_ACTIONS and key not in seen:
            seen.add(key)
            action, owner, due = DEFAULT_ACTIONS[key]
            if f.obligations:
                action += " (Agreement " + ", ".join(o["clause"] for o in f.obligations) + ")"
            out.append({"action": action, "owner_role": owner, "due_in_days": due, "evidence_ids": [f.evidence_id]})
    return out


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)


def validate_submission(partner_id: str, submission: dict, findings: list[Finding],
                        ledger: EvidenceLedger) -> ValidationResult:
    """Guardrails on what the model writes into the system of record."""
    errors: list[str] = []
    summary = submission.get("summary", "")
    if not summary or len(summary) > 800:
        errors.append("summary must be 1 to 800 characters")
    for i, fu in enumerate(submission.get("follow_ups", [])):
        if fu.get("owner_role") not in FOLLOW_UP_OWNERS:
            errors.append(f"follow_ups[{i}].owner_role must be one of {FOLLOW_UP_OWNERS}")
        if not fu.get("evidence_ids"):
            errors.append(f"follow_ups[{i}] must cite at least one evidence id")
        for eid in fu.get("evidence_ids", []):
            ev = ledger.get(eid)
            if ev is None:
                errors.append(f"follow_ups[{i}] cites unknown evidence id {eid}")
            elif ev.partner_id != partner_id:
                errors.append(f"follow_ups[{i}] cites evidence {eid} from another partner")
    cited = {eid for fu in submission.get("follow_ups", []) for eid in fu.get("evidence_ids", [])}
    for f in findings:
        if f.severity in ("high", "critical") and f.evidence_id not in cited:
            errors.append(f'{f.severity} finding "{f.title}" ({f.evidence_id}) has no follow-up')
    # BSA/AML decisions belong to the Bank's BSA Officer, never a partner or partner manager.
    bsa_ids = {f.evidence_id for f in findings if f.area == "bsa_aml" and f.severity != "info"}
    for i, fu in enumerate(submission.get("follow_ups", [])):
        if set(fu.get("evidence_ids", [])) & bsa_ids and fu.get("owner_role") != "bsa_officer":
            errors.append(f"follow_ups[{i}] covers a BSA/AML finding and must be owned by bsa_officer")
    if re.search(r"\bSARs?\b.*\b(filed|file|filing)\b", summary, re.IGNORECASE):
        errors.append("summary must not say whether a SAR was or will be filed")
    return ValidationResult(not errors, errors)


def render_markdown(rec: dict) -> str:
    r = rec["risk"]
    lines = [
        f"# Oversight record {rec['record_id']}",
        "",
        f"**Partner:** {rec['partner_name']} (tier {rec['partner_tier']})  ",
        f"**Run date:** {rec['run_date']}  ",
        f"**Risk:** {r['rating']} ({r['score']}/100)  ",
        f"**Status:** {rec['status'].replace('_', ' ')}  ",
        f"**Written by:** {rec['written_by']}",
        "",
        "## Summary",
        rec["summary"],
        "",
        "## Findings",
        "| Area | Severity | Finding | Detail | Agreement | Evidence |",
        "|---|---|---|---|---|---|",
    ]
    for f in rec["findings"]:
        detail = f["detail"].replace("|", "\\|")
        clauses = ", ".join(f"§{o['clause']}" for o in f.get("obligations", []))
        lines.append(f"| {f['area']} | {f['severity']} | {f['title']} | {detail} | {clauses} | `{f['evidence_id']}` |")
    lines += ["", "## Follow-ups"]
    if rec["follow_ups"]:
        lines += ["| Action | Owner | Due | Evidence |", "|---|---|---|---|"]
        for fu in rec["follow_ups"]:
            lines.append(f"| {fu['action']} | {fu['owner_role']} | {'today' if fu['due_in_days'] == 0 else str(fu['due_in_days']) + ' day(s)'} | "
                         + ", ".join(f"`{e}`" for e in fu["evidence_ids"]) + " |")
    else:
        lines.append("None.")
    refs = {}
    for f in rec["findings"]:
        for o in f.get("obligations", []):
            refs[o["clause"]] = o
    if refs:
        agreement = rec.get("agreement", {})
        lines += ["", f"## Program agreement and regulatory references ({agreement.get('agreement_id', 'n/a')})",
                  "| Clause | Area | Obligation | Rules |", "|---|---|---|---|"]
        for cid in sorted(refs, key=lambda c: [int(x) for x in c.split(".")]):
            o = refs[cid]
            lines.append(f"| §{cid} | {o['group']} | {o['title']} | {'; '.join(o['regs'])} |")
        lines.append("")
        lines.append("_Regulatory references are cited for illustration. Not legal advice._")
    lines += ["", "## Evidence"]
    for ev in rec["evidence"]:
        lines.append(f"- `{ev['id']}` {ev['source']}: {ev['summary']} (sha `{ev['digest']}`)")
    lines += ["", f"_Chain hash: `{rec.get('hash', 'n/a')}`_", ""]
    return "\n".join(lines)
