"""SLA review: availability, latency and incident acknowledgement against targets."""
from __future__ import annotations

import csv

from ...config import Partner, Program
from ...evidence import EvidenceLedger
from . import Finding


def load_metrics(program: Program) -> dict[str, dict]:
    with open(program.data_dir / "sla_metrics.csv", newline="") as f:
        return {row["partner_id"]: row for row in csv.DictReader(f)}


def review_sla(partner: Partner, program: Program, ledger: EvidenceLedger) -> list[Finding]:
    t = program.targets
    row = load_metrics(program).get(partner.id)
    if row is None:
        ev = ledger.add(partner.id, "sla", "No SLA metrics received", {})
        return [Finding(partner.id, "sla", "high", "SLA metrics missing",
                        "No metrics were reported for this period.", ev.id)]
    uptime = float(row["uptime_pct"])
    p95 = int(row["api_p95_ms"])
    ack = int(row["max_incident_ack_minutes"])
    incidents = int(row["sev1_sev2_incidents"])
    ev = ledger.add(partner.id, "sla", f"SLA metrics for {row['period']}", {
        "period": row["period"], "uptime_pct": uptime, "target_uptime_pct": t.uptime_pct,
        "api_p95_ms": p95, "target_api_p95_ms": t.api_p95_ms,
        "sev1_sev2_incidents": incidents, "max_incident_ack_minutes": ack,
        "target_incident_ack_minutes": t.incident_ack_minutes,
    })
    out: list[Finding] = []
    if uptime < t.uptime_pct:
        # Minutes of downtime above the allowance in a 30 day month.
        over = round((t.uptime_pct - uptime) / 100 * 30 * 24 * 60)
        out.append(Finding(partner.id, "sla", "high", "Availability below SLA",
                           f"{uptime}% vs {t.uptime_pct}% target (about {over} minutes over allowance).", ev.id))
    if p95 > t.api_p95_ms:
        out.append(Finding(partner.id, "sla", "medium", "API latency above target",
                           f"p95 {p95} ms vs {t.api_p95_ms} ms target.", ev.id))
    if incidents and ack > t.incident_ack_minutes:
        out.append(Finding(partner.id, "sla", "medium", "Slow incident acknowledgement",
                           f"Slowest Sev1/Sev2 acknowledgement took {ack} min vs {t.incident_ack_minutes} min target.",
                           ev.id))
    if not out:
        out.append(Finding(partner.id, "sla", "info", "SLA within targets",
                           f"Uptime {uptime}%, p95 {p95} ms, {incidents} incident(s) acknowledged in time.", ev.id))
    return out
