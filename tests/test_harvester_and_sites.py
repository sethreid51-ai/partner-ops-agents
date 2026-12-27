import json

from partnerops.cli import DEFAULT_SPEC
from partnerops.harvester import harvest, kb
from partnerops.harvester.sources import load_spec
from partnerops.sites import generator


def test_harvest_drops_internal_and_redacts(program):
    data = harvest.harvest(program, DEFAULT_SPEC)
    blob = json.dumps(data)
    assert data["generated_from"]["internal_dropped"] == 2   # one internal ticket, one SAR question
    assert "example.com" not in blob and "555-201" not in blob
    assert "SAR was filed" not in blob and "TM-5501" not in blob
    assert all(e["topics"] and e["lifecycle"] for e in data["entries"])


def test_harvest_finds_doc_gap(program):
    gaps = harvest.harvest(program, DEFAULT_SPEC)["doc_gaps"]
    assert [g["error_code"] for g in gaps] == ["rate_limited"]


def test_merges_same_question_across_sources(program):
    entries = harvest.harvest(program, DEFAULT_SPEC)["entries"]
    limit = next(e for e in entries if "limit_exceeded" in e["question"])
    assert {s["ref"] for s in limit["sources"]} >= {"T-0912", "T-1003", "limit_exceeded"}
    # different error codes must not be merged just because the wording is similar
    assert not any({"limit_exceeded", "kyc_review_required"} <= {s["ref"] for s in e["sources"]} for e in entries)


def test_redact():
    assert kb.redact("call 910-555-1234 or a@b.co, acct 123456789012") == "call [phone] or [email], acct [number]"


def test_search_ranks_relevant_first(program):
    entries = [kb.Entry(**e) for e in harvest.harvest(program, DEFAULT_SPEC)["entries"]]
    top = kb.Index(entries).search("daily cutoff time")[0][1]
    assert "cutoff" in top.question.lower()


def test_site_build(program, tmp_path):
    kb_data = harvest.harvest(program, DEFAULT_SPEC)
    files = generator.build_site(load_spec(DEFAULT_SPEC), program, tmp_path, kb_data)
    names = {f.relative_to(tmp_path).as_posix() for f in files}
    assert {"index.html", "reference.html", "faq.html", "partners/larkspire.html"} <= names
    larkspire = (tmp_path / "partners" / "larkspire.html").read_text()
    tidelane = (tmp_path / "partners" / "tidelane.html").read_text()
    assert "/statements" in larkspire and "/statements" not in tidelane     # only the partner's APIs
    assert "Statements API v2 cutover" in larkspire                          # milestones from the board
    assert "limit_exceeded" in (tmp_path / "faq.html").read_text()
    assert "<script>alert" not in (tmp_path / "reference.html").read_text()
    obligations = (tmp_path / "obligations.html").read_text()
    assert "BSA/AML" in obligations and "31 CFR 1020.220" in obligations and "Regulation E" in obligations
    assert "PA-2023-009" in larkspire and "Transaction monitoring" in larkspire


def test_faq_data_cannot_break_out_of_the_script_tag(program, tmp_path):
    from partnerops.sites import generator as g
    html = g.build_faq({"entries": [{"question": "</script><script>alert(1)</script>", "answer": "a & b",
                                     "topics": ["api"], "lifecycle": ["implementation"]}]})
    assert "</script><script>alert" not in html and "\\u003c/script" in html


def test_agreement_clauses_become_faqs(program):
    entries = harvest.harvest(program, DEFAULT_SPEC)["entries"]
    ofac = next(e for e in entries if "sanctions screening" in e["question"].lower())
    assert "§4.3" in ofac["answer"] and "bsa_aml" in ofac["topics"]
