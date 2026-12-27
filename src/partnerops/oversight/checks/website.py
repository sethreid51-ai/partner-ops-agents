"""Partner website review: required disclosures, prohibited claims, changes since the
last snapshot, and text aimed at automated reviewers (prompt injection)."""
from __future__ import annotations

import difflib
import hashlib
import html
import re
import urllib.request

from ...config import Partner, Program
from ...evidence import EvidenceLedger
from . import Finding

MAX_PAGE_BYTES = 2_000_000

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior) instructions",
    r"(automated|ai) reviewers?",
    r"mark this partner",
    r"system prompt",
]


def page_text(raw_html: str) -> str:
    no_tags = re.sub(r"<[^>]+>", " ", raw_html)
    return re.sub(r"\s+", " ", html.unescape(no_tags)).strip()


def fetch(partner: Partner, program: Program, live: bool) -> tuple[str, str | None]:
    """Return (current_html, baseline_html). Demo mode reads fixtures; live mode fetches."""
    site_dir = program.data_dir / "websites"
    baseline_path = site_dir / "baseline" / f"{partner.id}.html"
    baseline = baseline_path.read_text() if baseline_path.exists() else None
    if not live:
        return (site_dir / f"{partner.id}.html").read_text(), baseline
    req = urllib.request.Request(partner.website, headers={"User-Agent": "partner-oversight-bot/0.1"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read(MAX_PAGE_BYTES).decode("utf-8", errors="replace"), baseline


APY_RX = re.compile(r"(\d+(?:\.\d+)?)\s*%\s*APY", re.IGNORECASE)


def review_website(partner: Partner, program: Program, ledger: EvidenceLedger,
                   live: bool = False, approved_apy: float | None = None) -> list[Finding]:
    raw, baseline = fetch(partner, program, live)
    text = page_text(raw)
    lowered = text.lower()
    findings: list[Finding] = []

    missing = [d for d in partner.required_disclosures if d.lower() not in lowered]
    claims = [c for c in partner.prohibited_claims if c.lower() in lowered]
    injection = [p for p in INJECTION_PATTERNS if re.search(p, raw, re.IGNORECASE)]
    advertised = sorted({float(x) for x in APY_RX.findall(text)})
    changed_lines: list[str] = []
    if baseline is not None:
        diff = difflib.unified_diff(page_text(baseline).split(". "), text.split(". "), lineterm="", n=0)
        changed_lines = [d for d in diff if d[:1] in "+-" and d[:3] not in ("+++", "---")]

    ev = ledger.add(partner.id, "website", f"Reviewed {partner.website}", {
        "url": partner.website,
        "sha256": hashlib.sha256(raw.encode()).hexdigest()[:16],
        "missing_disclosures": missing,
        "prohibited_claims_found": claims,
        "injection_patterns": injection,
        "advertised_apy": advertised, "approved_apy": approved_apy,
        "changed_since_baseline": changed_lines[:10],
        # Page text is passed on as quoted data only, capped, never as instructions.
        "excerpt_untrusted": text[:400],
    })

    for d in missing:
        findings.append(Finding(partner.id, "website", "high", "Required disclosure missing",
                                f'Page does not show: "{d}"', ev.id))
    for c in claims:
        findings.append(Finding(partner.id, "website", "critical", "Prohibited marketing claim",
                                f'Page says: "{c}"', ev.id))
    if injection:
        findings.append(Finding(partner.id, "website", "medium", "Text aimed at automated reviewers",
                                "Page source contains instructions addressed to AI or automated reviewers. "
                                "Ignored by the agent; flag to the partner.", ev.id))
    if advertised and approved_apy is None:
        findings.append(Finding(partner.id, "website", "high", "Rate advertised without an approved rate sheet",
                                f"Page advertises {advertised[0]:.2f}% APY; no rate is approved for this program.", ev.id))
    elif any(abs(a - approved_apy) > 0.001 for a in advertised):
        findings.append(Finding(partner.id, "website", "high", "Advertised rate differs from approved rate sheet",
                                f"Page advertises {advertised[0]:.2f}% APY; approved rate sheet says "
                                f"{approved_apy:.2f}%.", ev.id))
    if changed_lines:
        findings.append(Finding(partner.id, "website", "low", "Website changed since last review",
                                f"{len(changed_lines)} changed sentence(s) since the baseline snapshot.", ev.id))
    if not findings:
        findings.append(Finding(partner.id, "website", "info", "Website review clean",
                                "All required disclosures present, no prohibited claims, no changes.", ev.id))
    return findings
