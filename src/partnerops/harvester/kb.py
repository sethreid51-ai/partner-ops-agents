"""Knowledge base: redaction, topic and lifecycle tagging, de-duplication and BM25 search."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field

from .sources import Candidate

# BSA/AML confidentiality: never publish whether a SAR exists, or any alert or case id.
BSA_BLOCK = re.compile(r"\bSARs?\b[^.]*\b(was|were|has been|have been|will be|is being)\s+filed|"
                       r"\b(TM|OF|CIP)-\d{3,}\b", re.IGNORECASE)

REDACTIONS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b"), "[phone]"),
    (re.compile(r"\b\d{9,17}\b"), "[number]"),
]

TOPICS = {
    "legal": ["agreement", "termination", "audit", "examination", "record", "retain"],
    "bsa_aml": ["bsa", "aml", "ofac", "sanction", "cip", "suspicious", "sar", "monitoring", "identity"],
    "compliance": ["disclosure", "complaint", "regulation", "marketing", "apy", "rate", "udaap", "error claim"],
    "banking": ["account", "deposit", "fdic", "kyc", "balance", "statement", "bank", "limit"],
    "oversight": ["oversight", "review", "sla", "complaint", "disclosure", "website", "finding", "incident"],
    "data": ["reconcile", "ledger", "file", "feed", "cutoff", "total", "report", "positions"],
    "api": ["api", "post /", "get /", "webhook", "idempotency", "422", "409", "429", "503", "retry", "endpoint"],
}
LIFECYCLE = {
    "due_diligence": ["disclosure", "website", "review", "sla", "fdic", "agreement", "audit", "bsa"],
    "implementation": ["idempotency", "webhook", "sandbox", "kyc", "post ", "call ", "header"],
    "live_operations": ["reconcile", "cutoff", "complaint", "incident", "batch", "limit", "settled", "daily"],
}
STOP = set(
    "a an the of to and or in on for is are do does i we our my you your with what how why when can "
    "it be this that at by from as".split()
)


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_]+", text.lower()) if t not in STOP]


def redact(text: str) -> str:
    for rx, sub in REDACTIONS:
        text = rx.sub(sub, text)
    return text


def tag(text: str, table: dict[str, list[str]]) -> list[str]:
    low = text.lower()
    hits = [k for k, words in table.items() if any(w in low for w in words)]
    return hits or [next(iter(table))]


@dataclass
class Entry:
    id: str
    question: str
    answer: str
    topics: list[str]
    lifecycle: list[str]
    sources: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


IDENT = re.compile(r"[a-z]+(?:[_.][a-z]+)+|/[a-z_/{}]+")


def identifiers(text: str) -> set[str]:
    """Error codes, webhook names and paths: the terms two questions must share to be the same."""
    return set(IDENT.findall(text.lower()))


def same_question(a: str, b: str) -> bool:
    ia, ib = identifiers(a), identifiers(b)
    if ia and ib:
        return bool(ia & ib) and similarity(a, b) >= 0.12
    if ia or ib:
        return False
    return similarity(a, b) >= 0.5


def similarity(a: str, b: str) -> float:
    ta, tb = set(tokens(a)), set(tokens(b))
    return len(ta & tb) / max(1, len(ta | tb))


def build(candidates: list[Candidate]) -> list[Entry]:
    """Drop internal items, redact, merge near-duplicate questions, tag topics and lifecycle stage."""
    entries: list[Entry] = []
    for c in candidates:
        if c.visibility != "partner" or BSA_BLOCK.search(f"{c.question} {c.answer}"):
            continue
        q, a = redact(c.question), redact(c.answer)
        src = {"type": c.source, "ref": c.ref}
        match = next((e for e in entries if same_question(e.question, q)), None)
        if match:
            match.sources.append(src)
            if c.source in ("spec", "api_log") and a not in match.answer:
                match.answer += f" Reference: {a}"  # keep the human answer first, add the generated fact
            continue
        text = f"{q} {a}"
        entries.append(Entry(f"KB-{len(entries) + 1:03d}", q, a, tag(text, TOPICS), tag(text, LIFECYCLE), [src]))
    return entries


class Index:
    """Small BM25 index so `partnerops kb search` works with no extra dependencies."""

    def __init__(self, entries: list[Entry], k1: float = 1.4, b: float = 0.75) -> None:
        self.entries, self.k1, self.b = entries, k1, b
        self.docs = [tokens(f"{e.question} {e.question} {e.answer}") for e in entries]
        self.avg = sum(map(len, self.docs)) / max(1, len(self.docs))
        df = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 5) -> list[tuple[float, Entry]]:
        q = tokens(query)
        scored = []
        for e, d in zip(self.entries, self.docs, strict=True):
            tf = Counter(d)
            s = sum(self.idf.get(t, 0) * tf[t] * (self.k1 + 1)
                    / (tf[t] + self.k1 * (1 - self.b + self.b * len(d) / self.avg)) for t in q if t in tf)
            if s > 0:
                scored.append((round(s, 3), e))
        return sorted(scored, key=lambda x: -x[0])[:k]
