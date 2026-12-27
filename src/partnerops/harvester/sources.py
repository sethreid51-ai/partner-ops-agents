"""Extractors. Each yields raw question/answer candidates with their source."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Candidate:
    question: str
    answer: str
    source: str                 # ticket | doc | api_log | spec
    ref: str                    # e.g. T-0912, oversight-faq.md, POST /transfers
    visibility: str = "partner"  # partner | internal
    extra: dict = field(default_factory=dict)


VERBS = {"open", "get", "send", "list", "subscribe", "create", "close", "read", "update"}


def from_tickets(path: Path) -> list[Candidate]:
    raw = json.loads(path.read_text())
    return [Candidate(t["question"], t["resolution"], "ticket", t["id"], t.get("visibility", "partner"))
            for t in raw["tickets"]]


def from_docs(doc_dir: Path) -> list[Candidate]:
    out = []
    for md in sorted(doc_dir.glob("*.md")):
        parts = re.split(r"^###\s*Q:\s*", md.read_text(), flags=re.MULTILINE)[1:]
        for part in parts:
            q, _, a = part.partition("\n")
            out.append(Candidate(q.strip(), " ".join(a.split()), "doc", md.name))
    return out


def load_spec(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def from_spec(spec: dict) -> list[Candidate]:
    out = []
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            summary = op["summary"][0].lower() + op["summary"][1:]
            verb = summary.split()[0]
            q = f"How do I {summary}?" if verb in VERBS else f"How do I get {summary}?"
            bits = [op.get("description", op["summary"]).rstrip(".") + "."]
            params = [p for p in op.get("parameters", []) if "$ref" in p]
            if any("IdempotencyKey" in p["$ref"] for p in params):
                bits.append("Send an Idempotency-Key header; retries with the same key return the original result.")
            errs = [f"{code} {r['description']}" for code, r in op.get("responses", {}).items() if code[0] in "45"]
            if errs:
                bits.append("Errors to handle: " + "; ".join(errs) + ".")
            out.append(Candidate(q, f"Call {method.upper()} {path}. " + " ".join(bits), "spec",
                                 f"{method.upper()} {path}", extra={"tag": op.get("tags", [""])[0]}))
    for ev in spec.get("x-webhook-events", []):
        out.append(Candidate(f"What does the {ev['name']} webhook mean?", ev["description"], "spec",
                             f"webhook {ev['name']}", extra={"tag": "webhooks"}))
    return out


def from_agreements(path: Path) -> list[Candidate]:
    """Program agreement clauses become plain-language FAQs that cite the clause and the rules."""
    raw = yaml.safe_load(path.read_text())
    regs = raw["regulations"]
    out = []
    for s in raw["template"]["sections"]:
        rules = "; ".join(regs[r]["name"] for r in s["regs"])
        out.append(Candidate(f"What does the program agreement require for {s['title'].lower()}?",
                             f"{s['text']} (Program Agreement §{s['id']}. Related rules: {rules}.)",
                             "agreement", f"§{s['id']}", extra={"group": s["group"]}))
    return out


def from_api_logs(path: Path, spec: dict) -> tuple[list[Candidate], list[dict]]:
    """Turn recurring API errors into FAQs, and report error codes the docs don't explain."""
    documented = {e["code"]: e for e in spec.get("x-error-codes", [])}
    counts: Counter = Counter()
    where: dict[str, set] = defaultdict(set)
    partners: dict[str, set] = defaultdict(set)
    status: dict[str, int] = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        code = rec.get("error_code")
        if not code:
            continue
        counts[code] += 1
        where[code].add(f"{rec['method']} {rec['path']}")
        partners[code].add(rec["partner_id"])
        status[code] = rec["status"]
    out, gaps = [], []
    for code, n in counts.most_common():
        eps = ", ".join(sorted(where[code]))
        if code in documented:
            meaning = documented[code]["meaning"]
            out.append(Candidate(f"Why do I get {code} ({status[code]})?",
                                 f"{meaning} Seen {n} time(s) in the last week on {eps}.", "api_log", code,
                                 extra={"count": n, "partners": len(partners[code])}))
        else:
            gaps.append({"error_code": code, "http": status[code], "count": n, "endpoints": sorted(where[code]),
                         "partners": len(partners[code]),
                         "action": "Undocumented error seen in production traffic. Add it to the API reference."})
    return out, gaps
