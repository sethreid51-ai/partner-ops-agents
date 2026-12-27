"""Load program config (partners, SLA targets) from a TOML file."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "demo"


@dataclass(frozen=True)
class Partner:
    id: str
    name: str
    product: str
    tier: str
    website: str
    required_disclosures: list[str] = field(default_factory=list)
    prohibited_claims: list[str] = field(default_factory=list)
    apis: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Targets:
    uptime_pct: float
    api_p95_ms: int
    incident_ack_minutes: int
    ticket_max_age_days: int
    complaint_max_age_days: int
    deposit_variance_usd: float


@dataclass(frozen=True)
class Program:
    bank_name: str
    as_of: str
    targets: Targets
    partners: list[Partner]
    data_dir: Path

    def partner(self, partner_id: str) -> Partner:
        for p in self.partners:
            if p.id == partner_id:
                return p
        raise KeyError(f"unknown partner: {partner_id}")


def load_program(data_dir: Path | str = DEFAULT_DATA_DIR) -> Program:
    data_dir = Path(data_dir)
    raw = tomllib.loads((data_dir / "partners.toml").read_text())
    return Program(
        bank_name=raw["program"]["bank_name"],
        as_of=raw["program"]["as_of"],
        targets=Targets(**raw["targets"]),
        partners=[Partner(**p) for p in raw["partners"]],
        data_dir=data_dir,
    )
