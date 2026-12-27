"""Run the harvest: extract, build the knowledge base, optionally polish answers with Claude."""
from __future__ import annotations

import json
from pathlib import Path

from .. import llm
from ..config import Program
from . import kb, sources

POLISH_SYSTEM = """You edit a bank's partner-facing FAQ for fintech engineers and program managers.
Rewrite the answer so it is accurate to the given sources, plain, and at most 3 sentences.
Never add facts that are not in the sources. Never include personal data, internal notes or
anything marked internal. Keep endpoint names, error codes and numbers exactly as given."""

POLISH_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["question", "answer"],
                 "properties": {"question": {"type": "string"}, "answer": {"type": "string"}}}


def harvest(program: Program, spec_path: Path, use_claude: bool = False) -> dict:
    kdir = program.data_dir / "knowledge"
    spec = sources.load_spec(spec_path)
    log_cands, gaps = sources.from_api_logs(kdir / "api_logs.jsonl", spec)
    # Order matters for merging: human answers first, then generated ones.
    cands = sources.from_docs(kdir / "docs") + sources.from_tickets(kdir / "tickets_resolved.json") \
        + sources.from_agreements(program.data_dir / "program_agreements.yaml") + log_cands + sources.from_spec(spec)
    entries = kb.build(cands)
    if use_claude:
        for e in entries:
            out = llm.structured_call(POLISH_SYSTEM, json.dumps(e.to_dict()), POLISH_SCHEMA, max_tokens=2000)
            e.question, e.answer = kb.redact(out["question"]), kb.redact(out["answer"])
    dropped = sum(c.visibility != "partner" or bool(kb.BSA_BLOCK.search(f"{c.question} {c.answer}"))
                  for c in cands)
    return {
        "generated_from": {"candidates": len(cands), "internal_dropped": dropped,
                           "sources": sorted({c.source for c in cands})},
        "entries": [e.to_dict() for e in entries],
        "doc_gaps": gaps,
    }


def write(kb_data: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "knowledge-base.json"
    path.write_text(json.dumps(kb_data, indent=2))
    lines = ["# Partner knowledge base", "",
             f"{len(kb_data['entries'])} answers from {kb_data['generated_from']['candidates']} candidates "
             f"({kb_data['generated_from']['internal_dropped']} internal item(s) left out).", ""]
    if kb_data["doc_gaps"]:
        lines += ["## Documentation gaps", ""]
        lines += [f"- `{g['error_code']}` ({g['http']}) seen {g['count']} time(s) on {', '.join(g['endpoints'])}: "
                  f"{g['action']}" for g in kb_data["doc_gaps"]]
        lines.append("")
    for e in kb_data["entries"]:
        refs = ", ".join(f"{s['type']}:{s['ref']}" for s in e["sources"])
        lines += [f"### {e['question']}", e["answer"], "",
                  f"_Topics: {', '.join(e['topics'])} · Stage: {', '.join(e['lifecycle'])} · Sources: {refs}_", ""]
    (out_dir / "knowledge-base.md").write_text("\n".join(lines))
    return path


def load_index(path: Path) -> kb.Index:
    data = json.loads(path.read_text())
    return kb.Index([kb.Entry(**e) for e in data["entries"]])
