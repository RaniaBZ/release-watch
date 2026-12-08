from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FindingKind = Literal["breaking", "security", "deprecation"]


class Release(BaseModel):
    repo: str
    id: int
    tag: str
    name: str = ""
    url: str = ""
    published_at: str = ""
    body: str = ""
    prerelease: bool = False


class Finding(BaseModel):
    kind: FindingKind
    summary: str = Field(description="One sentence, in plain English, of what changed and who is affected.")
    evidence: str = Field(description="An exact quote copied from the release notes that supports this finding.")


class Analysis(BaseModel):
    findings: list[Finding] = Field(default_factory=list)


class Item(BaseModel):
    """A release that needs the reader's attention, after grounding."""

    release: Release
    findings: list[Finding]
    analysis_failed: bool = False


class Note(BaseModel):
    tag: str
    repo: str
    headline: str
    action: str


class Digest(BaseModel):
    notes: list[Note]
