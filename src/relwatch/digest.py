from __future__ import annotations

from .models import Digest, Item, Note

LABEL = {"breaking": "BREAKING", "security": "SECURITY", "deprecation": "deprecation"}


def fallback_notes(items: list[Item]) -> list[Note]:
    """Used when the writer agent fails or skips a release: built straight from the verified findings."""
    notes = []
    for i in items:
        if i.analysis_failed:
            head, act = "Could not be analysed automatically", "Read the release notes yourself."
        else:
            head = "; ".join(f"{LABEL[f.kind]}: {f.summary}" for f in i.findings)[:160]
            act = "Review the release notes before upgrading."
        notes.append(Note(tag=i.release.tag, repo=i.release.repo, headline=head, action=act))
    return notes


def merge_notes(items: list[Item], digest: Digest | None) -> list[Note]:
    """Keep the writer's note only for releases we actually sent it; fill any gap from the fallback."""
    by_key = {(n.repo, n.tag): n for n in (digest.notes if digest else [])}
    fb = {(n.repo, n.tag): n for n in fallback_notes(items)}
    out = []
    for i in items:
        k = (i.release.repo, i.release.tag)
        # A release we could not analyse always keeps the plain warning; the writer never saw real findings for it.
        out.append(fb[k] if i.analysis_failed else by_key.get(k) or fb[k])
    return out


def render_email(items: list[Item], notes: list[Note]) -> tuple[str, str]:
    n = len(items)
    subject = f"[release-watch] {n} release{'s need' if n != 1 else ' needs'} attention"
    lines = []
    for item, note in zip(items, notes):
        r = item.release
        lines.append(f"{r.repo} {r.tag}")
        lines.append(f"  {note.headline}")
        lines.append(f"  Do: {note.action}")
        for f in item.findings:
            lines.append(f"  - [{LABEL[f.kind]}] \"{f.evidence}\"")
        lines.append(f"  {r.url}")
        lines.append("")
    lines.append("Quotes above are copied from the release notes. Sent by release-watch.")
    return subject, "\n".join(lines)
