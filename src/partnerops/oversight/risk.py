"""Deterministic risk scoring. The model can explain a score but never set it."""
from __future__ import annotations

import math

from .checks import Finding

WEIGHTS = {"info": 0, "low": 5, "medium": 15, "high": 30, "critical": 50}
# Tier 1 partners carry the most customer exposure, so their findings weigh more.
TIER_MULTIPLIER = {"1": 1.2, "2": 1.0, "3": 0.8}


def score(findings: list[Finding], partner_tier: str) -> dict:
    raw = sum(WEIGHTS[f.severity] for f in findings)
    weighted = raw * TIER_MULTIPLIER.get(partner_tier, 1.0)
    # Saturating curve: one high finding is ~22, two ~39, and the score never hits 100.
    value = min(99, round(100 * (1 - math.exp(-weighted / 120))))
    if any(f.severity == "critical" for f in findings) or value >= 50:
        rating = "High"
    elif value >= 20:
        rating = "Moderate"
    else:
        rating = "Low"
    return {
        "score": value,
        "rating": rating,
        "requires_human_review": rating == "High",
        "drivers": [f"{f.area}: {f.title} ({f.severity})" for f in findings if WEIGHTS[f.severity] >= 15],
    }
