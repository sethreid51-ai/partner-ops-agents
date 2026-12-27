import pytest

from partnerops import cli
from partnerops.oversight.checks.deposits import safe_table


def test_options_work_after_the_subcommand(tmp_path):
    args = cli.build_parser().parse_args(["oversight", "run", "--planner", "scripted", "--out", str(tmp_path)])
    assert args.planner == "scripted" and args.out == str(tmp_path) and args.data  # top-level default kept
    args = cli.build_parser().parse_args(["--planner", "claude", "health", "run"])
    assert args.planner == "claude"


def test_demo_never_touches_the_real_log(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(cli.llm, "have_credentials", lambda: False)
    real = tmp_path / "real.sqlite3"
    real.write_text("keep me")
    assert cli.main(["--db", str(real), "--out", str(tmp_path / "out"), "demo"]) == 0
    assert real.read_text() == "keep me"
    assert (tmp_path / "out" / "site" / "obligations.html").exists()


def test_review_only_pending_records(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.llm, "have_credentials", lambda: False)
    db, out = str(tmp_path / "log.sqlite3"), str(tmp_path / "out")
    assert cli.main(["--db", db, "--out", out, "--planner", "scripted", "oversight", "run"]) == 0
    base = ["--db", db, "oversight", "review"]
    assert cli.main([*base, "OV-2026-12-26-tidelane", "--approve", "--reviewer", "A. Reviewer"]) == 0
    assert cli.main([*base, "OV-2026-12-26-tidelane", "--approve", "--reviewer", "A. Reviewer"]) == 1
    assert cli.main([*base, "OV-2026-12-26-bramblework", "--approve", "--reviewer", "A. Reviewer"]) == 1
    assert cli.main(["--db", db, "oversight", "verify"]) == 0


def test_kb_search_without_harvest(tmp_path):
    assert cli.main(["--out", str(tmp_path), "kb", "search", "cutoff"]) == 1


def test_databricks_table_names_are_validated():
    assert safe_table("main.oversight.bank_ledger") == "main.oversight.bank_ledger"
    for bad in ["x; DROP TABLE y", "a.b.c.d", "1abc", "t --"]:
        with pytest.raises(ValueError):
            safe_table(bad)
