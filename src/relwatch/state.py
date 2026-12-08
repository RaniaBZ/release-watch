"""Remembers which releases were already handled, so nothing is reported twice."""
from __future__ import annotations

import json
import os
import tempfile

KEEP = 200  # ids remembered per repo


class State:
    def __init__(self, data: dict | None = None):
        self.data = data or {}

    @classmethod
    def load(cls, path: str) -> "State":
        try:
            with open(path, encoding="utf-8") as f:
                return cls(json.load(f))
        except FileNotFoundError:
            return cls()

    def known(self, repo: str) -> bool:
        return repo in self.data

    def seen(self, repo: str) -> set[int]:
        return set(self.data.get(repo, []))

    def mark(self, repo: str, ids) -> None:
        merged = list(self.data.get(repo, []))
        for i in ids:
            if i not in merged:
                merged.append(i)
        self.data[repo] = merged[-KEEP:]

    def save(self, path: str) -> None:
        d = os.path.dirname(os.path.abspath(path))
        fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1, sort_keys=True)
        os.replace(tmp, path)
