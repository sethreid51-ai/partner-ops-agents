"""Command line entry point: `partnerops <module> <command>`. Run `partnerops demo` first."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import llm
from .config import DEFAULT_DATA_DIR, load_program
from .store import OversightLog

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SPEC = ROOT / "specs" / "quillbrook-core-api.yaml"


def _program(args):
    return load_program(args.data)


def _use_claude(choice: str) -> bool:
    if choice in ("claude", "agent-sdk"):
        return True
    if choice == "scripted":
        return False
    return llm.have_credentials()


def cmd_oversight_run(args) -> int:
    from .oversight import agent
    from .oversight.checks import deposits

    program = _program(args)
    log = OversightLog(args.db)
    source = deposits.DatabricksDepositSource() if args.deposits_source == "databricks" else None
    session = agent.Session(program, log, args.date or program.as_of, live_web=args.live_web, deposit_source=source)
    if args.planner == "agent-sdk":
        from .oversight import sdk_agent

        closing = sdk_agent.run_agent_sdk(session)
    elif _use_claude(args.planner):
        closing = agent.run_claude(session)
        missing = [p.id for p in program.partners if p.id not in session.records]
        if missing:
            print(f"warning: no record written for {', '.join(missing)}", file=sys.stderr)
    else:
        closing = agent.run_scripted(session)
    out = agent.write_outputs(session, Path(args.out) / "oversight", closing)
    print(closing)
    print(f"records: {out}")
    return 0


def cmd_oversight_review(args) -> int:
    log = OversightLog(args.db)
    rec = log.get(args.record_id)
    if not rec or rec["kind"] != "oversight":
        print(f"no oversight record {args.record_id}", file=sys.stderr)
        return 1
    current = log.review_status(args.record_id)
    if current != "pending_review":
        print(f"{args.record_id} is {current.replace('_', ' ')}, not pending review", file=sys.stderr)
        return 1
    decision = "approved" if args.approve else "rejected"
    body = {"target": args.record_id, "decision": decision, "reviewer": args.reviewer, "note": args.note or ""}
    log.append(f"RV-{args.record_id}-{len(log.latest('review', 1000)) + 1}", "review", rec["partner_id"],
               rec["run_date"], decision, body)
    print(f"{args.record_id}: {decision} by {args.reviewer}")
    return 0


def cmd_oversight_verify(args) -> int:
    ok, bad = OversightLog(args.db).verify()
    print("chain ok" if ok else f"chain broken at record #{bad}")
    return 0 if ok else 2


def cmd_health(args) -> int:
    from .health import digest

    program = _program(args)
    log = OversightLog(args.db)
    run_date = args.date or program.as_of
    result = digest.run_health(program, log, run_date, live=args.live)
    md = digest.write_digest(result, Path(args.out) / "health", use_claude=_use_claude(args.planner))
    log.append(f"HC-{run_date}-{len(log.latest('health', 1000)) + 1}", "health", None, run_date,
               result["overall"], result)
    print(md.read_text())
    return 0 if result["overall"] != "fail" or not args.fail_on_red else 3


def cmd_kb_harvest(args) -> int:
    from .harvester import harvest

    data = harvest.harvest(_program(args), Path(args.spec), use_claude=_use_claude(args.planner))
    path = harvest.write(data, Path(args.out) / "knowledge")
    print(f"{len(data['entries'])} entries, {len(data['doc_gaps'])} doc gap(s) -> {path}")
    return 0


def cmd_kb_search(args) -> int:
    from .harvester import harvest

    path = Path(args.out) / "knowledge" / "knowledge-base.json"
    if not path.exists():
        print(f"no knowledge base at {path}; run `partnerops kb harvest` first", file=sys.stderr)
        return 1
    idx = harvest.load_index(path)
    for score, e in idx.search(" ".join(args.query), k=args.k):
        print(f"[{score:5.2f}] {e.id} {e.question}\n        {e.answer}\n")
    return 0


def cmd_sites(args) -> int:
    from .harvester import kb as _  # noqa: F401  (ensures package import works)
    from .harvester.sources import load_spec
    from .sites import generator

    kb_path = Path(args.out) / "knowledge" / "knowledge-base.json"
    kb_data = json.loads(kb_path.read_text()) if kb_path.exists() else None
    files = generator.build_site(load_spec(Path(args.spec)), _program(args), Path(args.out) / "site",
                                 kb_data, use_claude=_use_claude(args.planner))
    print(f"wrote {len(files)} pages to {Path(args.out) / 'site'}")
    return 0


def cmd_demo(args) -> int:
    """Everything, offline, in dependency order: oversight -> health -> knowledge base -> site."""
    args.planner = "scripted"
    args.live_web = False
    args.deposits_source = "csv"
    args.live = False
    args.fail_on_red = False
    # The demo keeps its own log so it can never touch a real system of record passed with --db.
    args.db = str(Path(args.out) / "demo-oversight-log.sqlite3")
    Path(args.db).unlink(missing_ok=True)
    for step in (cmd_oversight_run, cmd_health, cmd_kb_harvest, cmd_sites):
        rc = step(args)
        if rc:
            return rc
    return cmd_oversight_verify(args)


def build_parser() -> argparse.ArgumentParser:
    def common(defaults: bool) -> argparse.ArgumentParser:
        """Shared options, accepted before or after the subcommand."""
        c = argparse.ArgumentParser(add_help=False)
        d = (lambda v: v) if defaults else (lambda v: argparse.SUPPRESS)
        c.add_argument("--data", default=d(str(DEFAULT_DATA_DIR)), help="program data directory")
        c.add_argument("--db", default=d("out/oversight-log.sqlite3"), help="oversight log (system of record)")
        c.add_argument("--out", default=d("out"), help="output directory")
        c.add_argument("--spec", default=d(str(DEFAULT_SPEC)), help="OpenAPI spec for the partner site and FAQ")
        c.add_argument("--date", default=d(None), help="run date, YYYY-MM-DD (default: program as_of)")
        c.add_argument("--planner", choices=["auto", "claude", "agent-sdk", "scripted"], default=d("auto"),
                       help="auto uses Claude when credentials are set, else the offline planner; "
                            "agent-sdk runs oversight on the Claude Agent SDK with hooks and subagents")
        return c

    p = argparse.ArgumentParser(prog="partnerops", description=__doc__, parents=[common(True)])
    leaf = common(False)
    sub = p.add_subparsers(dest="module", required=True)

    ov = sub.add_parser("oversight", help="daily partner oversight agent").add_subparsers(dest="cmd", required=True)
    r = ov.add_parser("run", parents=[leaf])
    r.add_argument("--live-web", action="store_true", help="fetch real partner websites instead of fixtures")
    r.add_argument("--deposits-source", choices=["csv", "databricks"], default="csv")
    r.set_defaults(fn=cmd_oversight_run)
    rv = ov.add_parser("review", parents=[leaf], help="human sign-off on a pending record")
    rv.add_argument("record_id")
    g = rv.add_mutually_exclusive_group(required=True)
    g.add_argument("--approve", action="store_true")
    g.add_argument("--reject", action="store_true")
    rv.add_argument("--reviewer", required=True)
    rv.add_argument("--note")
    rv.set_defaults(fn=cmd_oversight_review)
    ov.add_parser("verify", parents=[leaf], help="check the oversight log's hash chain").set_defaults(fn=cmd_oversight_verify)

    h = sub.add_parser("health", help="daily systems health check").add_subparsers(dest="cmd", required=True)
    hr = h.add_parser("run", parents=[leaf])
    hr.add_argument("--live", action="store_true", help="use live Zendesk and monday.com adapters")
    hr.add_argument("--fail-on-red", action="store_true", help="exit 3 when any system fails (for CI alerts)")
    hr.set_defaults(fn=cmd_health)

    k = sub.add_parser("kb", help="knowledge harvester").add_subparsers(dest="cmd", required=True)
    k.add_parser("harvest", parents=[leaf]).set_defaults(fn=cmd_kb_harvest)
    ks = k.add_parser("search", parents=[leaf])
    ks.add_argument("query", nargs="+")
    ks.add_argument("-k", type=int, default=5)
    ks.set_defaults(fn=cmd_kb_search)

    s = sub.add_parser("sites", help="partner implementation site").add_subparsers(dest="cmd", required=True)
    s.add_parser("build", parents=[leaf]).set_defaults(fn=cmd_sites)

    sub.add_parser("demo", parents=[leaf], help="run every module offline").set_defaults(fn=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
