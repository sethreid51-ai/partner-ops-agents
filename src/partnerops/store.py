"""Oversight log: an append-only, tamper-evident system of record backed by SQLite.

Each record stores the SHA-256 of the previous record, so editing or deleting history
breaks the chain and `verify()` reports it. Reviews are appended as new rows, never edits.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  record_id TEXT UNIQUE NOT NULL,
  kind TEXT NOT NULL,              -- oversight | review | health
  partner_id TEXT,
  run_date TEXT NOT NULL,
  status TEXT NOT NULL,            -- recorded | pending_review | approved | rejected
  body TEXT NOT NULL,              -- canonical JSON
  prev_hash TEXT NOT NULL,
  hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""
GENESIS = "0" * 64


class OversightLog:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    def _last_hash(self) -> str:
        row = self.db.execute("SELECT hash FROM records ORDER BY seq DESC LIMIT 1").fetchone()
        return row["hash"] if row else GENESIS

    @staticmethod
    def _hash(prev_hash: str, record_id: str, body: str) -> str:
        return hashlib.sha256(f"{prev_hash}|{record_id}|{body}".encode()).hexdigest()

    def append(self, record_id: str, kind: str, partner_id: str | None, run_date: str,
               status: str, body: dict) -> str:
        canonical = json.dumps(body, sort_keys=True, default=str)
        prev = self._last_hash()
        h = self._hash(prev, record_id, canonical)
        self.db.execute(
            "INSERT INTO records (record_id, kind, partner_id, run_date, status, body, prev_hash, hash, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (record_id, kind, partner_id, run_date, status, canonical, prev, h,
             datetime.now(UTC).isoformat(timespec="seconds")),
        )
        self.db.commit()
        return h

    def get(self, record_id: str) -> dict | None:
        row = self.db.execute("SELECT * FROM records WHERE record_id=?", (record_id,)).fetchone()
        return dict(row) if row else None

    def latest(self, kind: str | None = None, limit: int = 20) -> list[dict]:
        q = "SELECT * FROM records" + (" WHERE kind=?" if kind else "") + " ORDER BY seq DESC LIMIT ?"
        args = (kind, limit) if kind else (limit,)
        return [dict(r) for r in self.db.execute(q, args)]

    def review_status(self, record_id: str) -> str | None:
        """Current status of an oversight record, taking later review rows into account."""
        rec = self.get(record_id)
        if not rec:
            return None
        status = rec["status"]
        for r in self.db.execute("SELECT body FROM records WHERE kind='review' ORDER BY seq"):
            body = json.loads(r["body"])
            if body.get("target") == record_id:
                status = body["decision"]
        return status

    def verify(self) -> tuple[bool, int | None]:
        """Walk the chain. Returns (ok, first_bad_seq)."""
        prev = GENESIS
        for row in self.db.execute("SELECT * FROM records ORDER BY seq"):
            if row["prev_hash"] != prev or self._hash(prev, row["record_id"], row["body"]) != row["hash"]:
                return False, row["seq"]
            prev = row["hash"]
        return True, None
