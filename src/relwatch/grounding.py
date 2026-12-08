"""Code-side checks on what the model says. The model proposes, the code verifies."""
from __future__ import annotations

import re

from .models import Analysis, Finding, Release

ALERT_KINDS = ("breaking", "security")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[`*_>#]", "", s)).strip().lower()


def quote_in_notes(quote: str, body: str) -> bool:
    q = _norm(quote)
    return len(q) >= 12 and q in _norm(body)


def ground(analysis: Analysis, release: Release) -> tuple[list[Finding], int]:
    """Keep only findings whose evidence quote really appears in the release notes."""
    kept, dropped = [], 0
    for f in analysis.findings:
        if quote_in_notes(f.evidence, release.body):
            kept.append(f)
        else:
            dropped += 1
    return kept, dropped


def needs_alert(findings: list[Finding], alert_on=ALERT_KINDS) -> bool:
    return any(f.kind in alert_on for f in findings)
