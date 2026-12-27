"""Deterministic checks. Each returns a list of findings and registers evidence.

Checks never decide risk tiers and never write records; they only observe.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Finding:
    partner_id: str
    area: str            # website | sla | tickets | deposits | bsa_aml
    severity: str        # info | low | medium | high | critical
    title: str
    detail: str
    evidence_id: str
    obligations: list[dict] = field(default_factory=list)  # agreement clauses + regulations

    def to_dict(self) -> dict:
        return asdict(self)


SEVERITY_ORDER = ["info", "low", "medium", "high", "critical"]
