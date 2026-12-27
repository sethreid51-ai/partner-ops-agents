"""Daily deposit reconciliation: partner-reported activity vs the bank's ledger.

The default source is local CSV files. A Databricks SQL source is available behind
`--deposits-source databricks` for teams whose ledger lives in a lakehouse.
"""
from __future__ import annotations

import csv
import os
import re
from decimal import Decimal
from typing import Protocol

from ...config import Partner, Program
from ...evidence import EvidenceLedger
from . import Finding


class DepositSource(Protocol):
    def partner_reported(self, partner_id: str, day: str) -> list[dict]: ...
    def bank_ledger(self, partner_id: str, day: str) -> list[dict]: ...


class CsvDepositSource:
    def __init__(self, program: Program) -> None:
        self.dir = program.data_dir / "deposits"

    def _read(self, name: str, partner_id: str, day: str) -> list[dict]:
        with open(self.dir / name, newline="") as f:
            return [r for r in csv.DictReader(f) if r["partner_id"] == partner_id and r["date"] == day]

    def partner_reported(self, partner_id: str, day: str) -> list[dict]:
        return self._read("partner_reported.csv", partner_id, day)

    def bank_ledger(self, partner_id: str, day: str) -> list[dict]:
        return self._read("bank_ledger.csv", partner_id, day)


TABLE_RX = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){0,2}$")


def safe_table(name: str) -> str:
    """Table names can't be bound as SQL parameters, so only plain catalog.schema.table names are allowed."""
    if not TABLE_RX.match(name):
        raise ValueError(f"invalid table name: {name!r}")
    return name


class DatabricksDepositSource:
    """Reads both sides from Databricks SQL tables. Needs `pip install .[databricks]` and
    DATABRICKS_HOST, DATABRICKS_HTTP_PATH, DATABRICKS_TOKEN. Table names are configurable."""

    def __init__(self, reported_table: str | None = None, ledger_table: str | None = None) -> None:
        from databricks import sql  # imported lazily so the demo needs no Databricks install

        self.reported_table = safe_table(reported_table or os.environ.get("OVERSIGHT_REPORTED_TABLE",
                                                                          "oversight.partner_reported"))
        self.ledger_table = safe_table(ledger_table or os.environ.get("OVERSIGHT_LEDGER_TABLE", "oversight.bank_ledger"))
        self.conn = sql.connect(
            server_hostname=os.environ["DATABRICKS_HOST"],
            http_path=os.environ["DATABRICKS_HTTP_PATH"],
            access_token=os.environ["DATABRICKS_TOKEN"],
        )

    def _query(self, table: str, partner_id: str, day: str) -> list[dict]:
        with self.conn.cursor() as cur:
            cur.execute(
                f"SELECT partner_id, date, txn_id, account_ref, amount_usd FROM {table} "
                "WHERE partner_id = :pid AND date = :day",
                {"pid": partner_id, "day": day},
            )
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]

    def partner_reported(self, partner_id: str, day: str) -> list[dict]:
        return self._query(self.reported_table, partner_id, day)

    def bank_ledger(self, partner_id: str, day: str) -> list[dict]:
        return self._query(self.ledger_table, partner_id, day)


def reconcile(partner: Partner, program: Program, ledger: EvidenceLedger,
              source: DepositSource, day: str) -> list[Finding]:
    reported = {r["txn_id"]: r for r in source.partner_reported(partner.id, day)}
    booked = {r["txn_id"]: r for r in source.bank_ledger(partner.id, day)}
    amt = lambda r: Decimal(str(r["amount_usd"]))

    mismatched = [{"txn_id": k, "partner_usd": str(amt(reported[k])), "bank_usd": str(amt(booked[k]))}
                  for k in reported.keys() & booked.keys() if amt(reported[k]) != amt(booked[k])]
    missing_at_bank = sorted(reported.keys() - booked.keys())
    unexpected_at_bank = sorted(booked.keys() - reported.keys())
    if not reported and not booked:
        ev = ledger.add(partner.id, "deposits", "No deposit activity on either side", {"date": day})
        return [Finding(partner.id, "deposits", "medium", "No deposit activity reported",
                        f"No partner report and no ledger entries for {day}. Confirm the file was sent.", ev.id)]
    total_reported = sum((amt(r) for r in reported.values()), Decimal(0))
    total_booked = sum((amt(r) for r in booked.values()), Decimal(0))
    variance = total_reported - total_booked

    ev = ledger.add(partner.id, "deposits", f"Reconciled {len(reported)} partner vs {len(booked)} bank entries", {
        "date": day, "partner_total_usd": str(total_reported), "bank_total_usd": str(total_booked),
        "variance_usd": str(variance), "mismatched": sorted(mismatched, key=lambda m: m["txn_id"]),
        "missing_at_bank": missing_at_bank, "unexpected_at_bank": unexpected_at_bank,
    })
    out: list[Finding] = []
    tolerance = Decimal(str(program.targets.deposit_variance_usd))
    if mismatched:
        out.append(Finding(partner.id, "deposits", "high", "Amount mismatch",
                           f"{len(mismatched)} transaction(s) booked at a different amount: "
                           + ", ".join(m["txn_id"] for m in mismatched), ev.id))
    if missing_at_bank:
        out.append(Finding(partner.id, "deposits", "high", "Partner-reported deposit not on ledger",
                           ", ".join(missing_at_bank), ev.id))
    if unexpected_at_bank:
        out.append(Finding(partner.id, "deposits", "medium", "Ledger entry the partner did not report",
                           ", ".join(unexpected_at_bank), ev.id))
    if abs(variance) > tolerance and not out:
        out.append(Finding(partner.id, "deposits", "high", "Unexplained daily variance", f"${variance}", ev.id))
    if not out:
        out.append(Finding(partner.id, "deposits", "info", "Deposits reconciled",
                           f"{len(booked)} entries, ${total_booked} matched to the cent.", ev.id))
    else:
        out[0].detail += f" Net variance ${variance}."
    return out
