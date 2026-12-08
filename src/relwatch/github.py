"""Fetch releases from the public GitHub REST API (stdlib only)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Callable

from .models import Release

API = "https://api.github.com"
MAX_BODY_CHARS = 12_000

Fetcher = Callable[[str], list]


def http_fetch(url: str) -> list:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "release-watch"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def fetch_releases(repo: str, per_page: int = 15, fetch: Fetcher = http_fetch,
                   include_prereleases: bool = False) -> list[Release]:
    """Newest first. Drafts are never returned; pre-releases only if asked."""
    raw = fetch(f"{API}/repos/{repo}/releases?per_page={per_page}")
    out = []
    for r in raw:
        if r.get("draft"):
            continue
        if r.get("prerelease") and not include_prereleases:
            continue
        out.append(Release(
            repo=repo, id=r["id"], tag=r.get("tag_name") or "", name=r.get("name") or "",
            url=r.get("html_url") or "", published_at=r.get("published_at") or "",
            body=(r.get("body") or "").replace("\r\n", "\n"), prerelease=bool(r.get("prerelease")),
        ))
    return out


def clip(body: str, limit: int = MAX_BODY_CHARS) -> str:
    """The model sees at most `limit` characters; long notes are cut with a visible marker."""
    return body if len(body) <= limit else body[:limit] + "\n[release notes truncated]"
