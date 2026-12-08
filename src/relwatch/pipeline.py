from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .digest import merge_notes, render_email
from .github import Fetcher, fetch_releases, http_fetch
from .grounding import ALERT_KINDS, ground, needs_alert
from .models import Analysis, Digest, Item, Release
from .state import State


@dataclass
class Config:
    repos: list[str]
    alert_on: tuple = ALERT_KINDS
    include_prereleases: bool = False
    max_per_repo: int = 10
    model: str = "gpt-4.1-mini"


@dataclass
class Report:
    baselined: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    new_releases: int = 0
    alerted: int = 0
    quiet: int = 0
    dropped_ungrounded: int = 0
    analysis_failures: int = 0
    emailed: bool = False


def run(cfg: Config, state: State, analyzer: Callable[[Release], Analysis],
        writer: Callable[[list[Item]], Digest], notify: Callable[[str, str], None],
        fetch: Fetcher = http_fetch) -> Report:
    """One scheduled run. State is only advanced after the email (if any) was sent, so a failed send is retried."""
    rep = Report()
    pending: dict[str, list[int]] = {}
    items: list[Item] = []

    for repo in cfg.repos:
        try:
            releases = fetch_releases(repo, fetch=fetch, include_prereleases=cfg.include_prereleases)
        except Exception as e:  # one broken repo must not stop the others
            rep.errors.append(f"{repo}: {type(e).__name__}: {e}")
            continue
        if not state.known(repo):  # first sight: remember what exists, report nothing from the past
            state.mark(repo, [r.id for r in releases])
            rep.baselined.append(repo)
            continue
        seen = state.seen(repo)
        new = [r for r in reversed(releases) if r.id not in seen][: cfg.max_per_repo]
        pending[repo] = [r.id for r in new]
        for r in new:
            rep.new_releases += 1
            try:
                findings, dropped = ground(analyzer(r), r)
                rep.dropped_ungrounded += dropped
                item = Item(release=r, findings=findings)
            except Exception:
                rep.analysis_failures += 1
                item = Item(release=r, findings=[], analysis_failed=True)  # fail open: tell the reader
            if item.analysis_failed or needs_alert(item.findings, cfg.alert_on):
                items.append(item)
            else:
                rep.quiet += 1

    if items:
        try:
            digest = writer(items)
        except Exception:
            digest = None
        subject, body = render_email(items, merge_notes(items, digest))
        notify(subject, body)  # raises on failure -> state below is not advanced
        rep.alerted, rep.emailed = len(items), True

    for repo, ids in pending.items():
        state.mark(repo, ids)
    return rep
