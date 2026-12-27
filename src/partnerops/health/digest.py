"""Run all health checks and write a status digest (Markdown + JSON)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .. import llm
from ..compliance.agreements import load_agreements
from ..config import Program
from ..store import OversightLog
from . import checks, connectors

ICON = {"ok": "🟢", "warn": "🟡", "fail": "🔴"}


def collect(program: Program, log: OversightLog, live: bool = False) -> dict[str, connectors.SystemSnapshot]:
    return {
        "system_of_record": connectors.system_of_record(log),
        "ticketing": connectors.ticketing_zendesk_live() if live else connectors.ticketing_mock(program.data_dir),
        "project_board": connectors.board_monday_live() if live else connectors.board_mock(program.data_dir),
    }


def run_health(program: Program, log: OversightLog, run_date: str, now: datetime | None = None,
               live: bool = False) -> dict:
    now = now or datetime.fromisoformat(f"{run_date}T12:00:00+00:00")
    snaps = collect(program, log, live)
    issues: list[checks.Issue] = []
    for s in snaps.values():
        issues += checks.connectivity(s, now)
    issues += checks.system_of_record(snaps["system_of_record"], run_date)
    issues += checks.ticketing(snaps["ticketing"])
    issues += checks.board(snaps["project_board"], run_date)
    issues += checks.cross_system(snaps["system_of_record"], snaps["ticketing"], snaps["project_board"])
    issues += checks.agreements(program, load_agreements(program.data_dir), run_date)

    systems = {}
    for name in [*snaps, "cross_system", "agreements"]:
        levels = [i.level for i in issues if i.system == name]
        systems[name] = "fail" if "fail" in levels else "warn" if "warn" in levels else "ok"
    overall = "fail" if "fail" in systems.values() else "warn" if "warn" in systems.values() else "ok"
    return {"run_date": run_date, "overall": overall, "systems": systems,
            "issues": [i.to_dict() for i in issues]}


def headline(result: dict) -> str:
    bad = sorted((i for i in result["issues"] if i["level"] != "ok"), key=lambda i: i["level"] != "fail")
    fails = sum(i["level"] == "fail" for i in bad)
    if not bad:
        return "All systems healthy. Nothing needs attention."
    return f"{len(bad)} item(s) need attention ({fails} failing). Start with: {bad[0]['detail']}."


def narrate(result: dict) -> str:
    """Optional: Claude writes the headline from the structured result (no tools, no writes)."""
    out = llm.structured_call(
        "You write a 2 sentence morning status line for a program manager from a systems health "
        "result. Lead with what needs action. Plain words, no hype.",
        json.dumps(result),
        {"type": "object", "additionalProperties": False, "required": ["headline"],
         "properties": {"headline": {"type": "string"}}},
    )
    return out["headline"]


def render(result: dict, line: str) -> str:
    names = {"system_of_record": "System of record", "ticketing": "Ticketing", "project_board": "Project board",
             "cross_system": "Cross-system", "agreements": "Program agreements"}
    rows = ["# Systems health " + result["run_date"], "", f"**Overall:** {ICON[result['overall']]} "
            f"{result['overall'].upper()}", "", line, "", "| System | Status |", "|---|---|"]
    rows += [f"| {names[k]} | {ICON[v]} {v} |" for k, v in result["systems"].items()]
    rows += ["", "## Details", "| System | Level | Check | Detail |", "|---|---|---|---|"]
    order = {"fail": 0, "warn": 1, "ok": 2}
    for i in sorted(result["issues"], key=lambda x: order[x["level"]]):
        sysname = names.get(i["system"], i["system"])
        rows.append(f"| {sysname} | {ICON[i['level']]} {i['level']} | {i['check']} | {i['detail']} |")
    return "\n".join(rows) + "\n"


def write_digest(result: dict, out_dir: Path, use_claude: bool = False) -> Path:
    line = narrate(result) if use_claude else headline(result)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / f"health-{result['run_date']}.md"
    md.write_text(render(result, line))
    (out_dir / f"health-{result['run_date']}.json").write_text(json.dumps({**result, "headline": line}, indent=2))
    return md
