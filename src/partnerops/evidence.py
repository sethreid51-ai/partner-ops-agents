"""Evidence ledger.

Every check registers what it observed here and gets back an evidence id. The oversight
record may only cite ids that exist in the ledger, so the model cannot invent a finding.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Evidence:
    id: str
    partner_id: str
    source: str          # e.g. "website", "sla", "tickets", "deposits"
    summary: str
    data: dict

    def digest(self) -> str:
        body = json.dumps(asdict(self), sort_keys=True, default=str)
        return hashlib.sha256(body.encode()).hexdigest()[:12]


class EvidenceLedger:
    def __init__(self) -> None:
        self._items: dict[str, Evidence] = {}
        self._counters: dict[tuple[str, str], int] = {}

    def add(self, partner_id: str, source: str, summary: str, data: dict) -> Evidence:
        key = (partner_id, source)
        n = self._counters.get(key, 0) + 1
        self._counters[key] = n
        ev = Evidence(f"EV-{source}-{partner_id}-{n:02d}", partner_id, source, summary, data)
        self._items[ev.id] = ev
        return ev

    def get(self, evidence_id: str) -> Evidence | None:
        return self._items.get(evidence_id)

    def __contains__(self, evidence_id: str) -> bool:
        return evidence_id in self._items

    def for_partner(self, partner_id: str) -> list[Evidence]:
        return [e for e in self._items.values() if e.partner_id == partner_id]

    def all(self) -> list[Evidence]:
        return list(self._items.values())
