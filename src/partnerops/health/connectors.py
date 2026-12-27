"""Adapters for the three systems the program runs on.

Every adapter returns the same `SystemSnapshot`, so checks never care whether data came from
a fixture or a live API. CI and the demo use the mock adapters. The live Zendesk and Monday
adapters are small, readable starting points and need your own credentials.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from ..store import OversightLog


@dataclass
class SystemSnapshot:
    name: str                 # system_of_record | ticketing | project_board
    reachable: bool
    latency_ms: int
    last_sync: str | None = None
    data: dict = field(default_factory=dict)
    error: str | None = None


# ---- system of record -------------------------------------------------------
def system_of_record(log: OversightLog) -> SystemSnapshot:
    start = time.perf_counter()
    try:
        ok, bad_seq = log.verify()
        oversight = log.latest("oversight", limit=200)
        pending = [r for r in oversight if log.review_status(r["record_id"]) == "pending_review"]
        latest = oversight[0]["run_date"] if oversight else None
        data = {
            "chain_ok": ok, "first_bad_seq": bad_seq, "latest_run_date": latest,
            "pending_reviews": [{"record_id": r["record_id"], "partner_id": r["partner_id"],
                                 "run_date": r["run_date"]} for r in pending],
            "records": len(oversight),
        }
        return SystemSnapshot("system_of_record", True, round((time.perf_counter() - start) * 1000),
                              latest, data)
    except Exception as exc:  # the check reports failures, it never crashes the digest
        return SystemSnapshot("system_of_record", False, 0, error=str(exc))


# ---- ticketing --------------------------------------------------------------
def ticketing_mock(data_dir: Path) -> SystemSnapshot:
    raw = json.loads((data_dir / "systems" / "zendesk.json").read_text())
    tickets = json.loads((data_dir / "tickets.json").read_text())["tickets"]
    raw["tickets"] = tickets
    return SystemSnapshot("ticketing", raw["reachable"], raw["latency_ms"], raw["last_sync"], raw)


def ticketing_zendesk_live() -> SystemSnapshot:
    """Zendesk Search API. Needs ZENDESK_SUBDOMAIN, ZENDESK_EMAIL, ZENDESK_API_TOKEN.
    Assumes tickets carry a `partner_<id>` tag and follow-ups an `oversight-followup` tag."""
    sub, email, token = (os.environ[k] for k in ("ZENDESK_SUBDOMAIN", "ZENDESK_EMAIL", "ZENDESK_API_TOKEN"))
    q = urllib.parse.quote("type:ticket status<solved")
    req = urllib.request.Request(f"https://{sub}.zendesk.com/api/v2/search.json?query={q}")
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{email}/token:{token}".encode()).decode())
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.load(resp)
    except Exception as exc:
        return SystemSnapshot("ticketing", False, 0, error=str(exc))
    tickets, followups = [], []
    for t in body.get("results", []):
        tags = t.get("tags", [])
        pid = next((x[8:] for x in tags if x.startswith("partner_")), None)
        tickets.append({"id": str(t["id"]), "partner_id": pid, "status": t["status"],
                        "priority": t.get("priority"), "subject": t.get("subject")})
        if "oversight-followup" in tags:
            followups.append(str(t["id"]))
    return SystemSnapshot("ticketing", True, round((time.perf_counter() - start) * 1000),
                          time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                          {"tickets": tickets, "open_tickets": len(tickets), "breached_sla_tickets": [],
                           "tags_index": {"oversight-followup": followups}})


# ---- project board ----------------------------------------------------------
def board_mock(data_dir: Path) -> SystemSnapshot:
    raw = json.loads((data_dir / "systems" / "monday.json").read_text())
    return SystemSnapshot("project_board", raw["reachable"], raw["latency_ms"], raw["last_sync"], raw)


def board_monday_live(board_id: str | None = None) -> SystemSnapshot:
    """monday.com GraphQL API. Needs MONDAY_API_TOKEN and MONDAY_BOARD_ID. Expects columns
    titled Partner, Status and Due on the board."""
    board_id = board_id or os.environ["MONDAY_BOARD_ID"]
    query = ("query { boards(ids: [" + str(int(board_id)) + "]) { name items_page(limit: 200) "
             "{ items { id name column_values { column { title } text } } } } }")
    req = urllib.request.Request("https://api.monday.com/v2", data=json.dumps({"query": query}).encode(),
                                 headers={"Authorization": os.environ["MONDAY_API_TOKEN"],
                                          "Content-Type": "application/json"})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.load(resp)
    except Exception as exc:
        return SystemSnapshot("project_board", False, 0, error=str(exc))
    boards = []
    for b in body.get("data", {}).get("boards", []):
        items = []
        for it in b["items_page"]["items"]:
            cols = {c["column"]["title"].lower(): c["text"] for c in it["column_values"]}
            items.append({"id": it["id"], "name": it["name"], "partner_id": cols.get("partner"),
                          "status": cols.get("status"), "due": cols.get("due")})
        boards.append({"name": b["name"], "items": items})
    return SystemSnapshot("project_board", True, round((time.perf_counter() - start) * 1000),
                          time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), {"boards": boards})
