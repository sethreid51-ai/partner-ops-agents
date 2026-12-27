"""Health rules. Each returns `Issue`s; the digest turns them into a status board."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime

from .connectors import SystemSnapshot

LATENCY_WARN_MS = 500
STALE_AFTER_HOURS = 12


@dataclass
class Issue:
    system: str
    level: str      # ok | warn | fail
    check: str
    detail: str

    def to_dict(self) -> dict:
        return asdict(self)


def _hours_since(ts: str, now: datetime) -> float:
    then = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return (now - then).total_seconds() / 3600


def connectivity(s: SystemSnapshot, now: datetime) -> list[Issue]:
    if not s.reachable:
        return [Issue(s.name, "fail", "reachable", s.error or "no response")]
    out = []
    if s.latency_ms > LATENCY_WARN_MS:
        out.append(Issue(s.name, "warn", "latency", f"{s.latency_ms} ms (warn above {LATENCY_WARN_MS} ms)"))
    if s.last_sync and "T" in s.last_sync:
        hrs = _hours_since(s.last_sync, now)
        if hrs > STALE_AFTER_HOURS:
            out.append(Issue(s.name, "warn", "freshness", f"last sync {hrs:.0f} h ago"))
    return out or [Issue(s.name, "ok", "reachable", f"{s.latency_ms} ms")]


def system_of_record(s: SystemSnapshot, run_date: str) -> list[Issue]:
    if not s.reachable:
        return []
    d = s.data
    out = []
    if not d["chain_ok"]:
        out.append(Issue(s.name, "fail", "integrity", f"hash chain broken at record #{d['first_bad_seq']}"))
    else:
        out.append(Issue(s.name, "ok", "integrity", f"hash chain verified across {d['records']} record(s)"))
    if d["latest_run_date"] != run_date:
        out.append(Issue(s.name, "fail", "daily run", f"no oversight run for {run_date} "
                                                       f"(latest {d['latest_run_date']})"))
    for p in d["pending_reviews"]:
        age = (date.fromisoformat(run_date) - date.fromisoformat(p["run_date"])).days
        level = "warn" if age < 2 else "fail"
        out.append(Issue(s.name, level, "pending review", f"{p['record_id']} waiting on human sign-off"))
    return out


def ticketing(s: SystemSnapshot) -> list[Issue]:
    if not s.reachable:
        return []
    breached = s.data.get("breached_sla_tickets", [])
    if breached:
        return [Issue(s.name, "warn", "ticket SLA", f"{len(breached)} ticket(s) past SLA: {', '.join(breached)}")]
    return [Issue(s.name, "ok", "ticket SLA", f"{s.data.get('open_tickets', 0)} open, none past SLA")]


def board(s: SystemSnapshot, run_date: str) -> list[Issue]:
    if not s.reachable:
        return []
    out = []
    today = date.fromisoformat(run_date)
    for b in s.data.get("boards", []):
        for it in b["items"]:
            if (it.get("status") or "").lower() == "done":
                continue
            if it.get("status", "").lower() == "stuck":
                out.append(Issue(s.name, "warn", "stuck item", f"{it['id']} {it['name']} ({it['partner_id']})"))
            elif it.get("due") and date.fromisoformat(it["due"]) < today:
                out.append(Issue(s.name, "warn", "overdue item",
                                 f"{it['id']} {it['name']} was due {it['due']} ({it['partner_id']})"))
    return out or [Issue(s.name, "ok", "board", "no overdue or stuck items")]


def agreements(program, agreements_obj, run_date: str) -> list[Issue]:
    """Legal: every partner has an agreement in term and a current annual review."""
    today = date.fromisoformat(run_date)
    out = []
    for p in program.partners:
        for level, detail in agreements_obj.status(p.id, today):
            out.append(Issue("agreements", level, "program agreement", f"{p.id}: {detail}"))
    return out


def cross_system(sor: SystemSnapshot, tix: SystemSnapshot, brd: SystemSnapshot) -> list[Issue]:
    """Do the systems agree? Every partner waiting on review should be tracked in ticketing."""
    if not (sor.reachable and tix.reachable):
        return []
    by_id = {t["id"]: t for t in tix.data.get("tickets", [])}
    tagged = {by_id[t]["partner_id"] for t in tix.data.get("tags_index", {}).get("oversight-followup", [])
              if t in by_id}
    stuck = {it.get("partner_id"): it for b in (brd.data.get("boards", []) if brd.reachable else [])
             for it in b["items"] if (it.get("status") or "").lower() == "stuck"}
    out = []
    for p in sor.data.get("pending_reviews", []):
        if p["partner_id"] in stuck:
            it = stuck[p["partner_id"]]
            out.append(Issue("cross_system", "fail", "blocked remediation",
                             f"{p['partner_id']} is high risk and its board item {it['id']} ({it['name']}) is stuck"))
        if p["partner_id"] not in tagged:
            out.append(Issue("cross_system", "warn", "follow-up tracking",
                             f"{p['partner_id']} is high risk in the system of record but has no "
                             "oversight-followup ticket"))
    return out or [Issue("cross_system", "ok", "follow-up tracking", "every high-risk partner has a follow-up ticket")]
