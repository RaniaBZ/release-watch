import json

import pytest

from relwatch.digest import fallback_notes, merge_notes, render_email
from relwatch.github import MAX_BODY_CHARS, clip, fetch_releases
from relwatch.grounding import ground, needs_alert, quote_in_notes
from relwatch.models import Analysis, Digest, Item, Note, Release
from relwatch.notify import send_email
from relwatch.state import State
from helpers import FakeGitHub, finding, raw

BODY = "### Bug Fixes\n- Bump `pypdf` to 6.16.2 for security vulnerability\n- Fix a typo"


def test_fetch_skips_drafts_and_prereleases_by_default():
    gh = FakeGitHub({"o/r": [raw(3, "v3", draft=True), raw(2, "v2-rc", prerelease=True), raw(1, "v1")]})
    assert [r.tag for r in fetch_releases("o/r", fetch=gh)] == ["v1"]
    assert [r.tag for r in fetch_releases("o/r", fetch=gh, include_prereleases=True)] == ["v2-rc", "v1"]


def test_fetch_handles_null_body_and_crlf():
    r = raw(1, "v1")
    r["body"] = None
    assert fetch_releases("o/r", fetch=FakeGitHub({"o/r": [r]}))[0].body == ""
    r["body"] = "a\r\nb"
    assert fetch_releases("o/r", fetch=FakeGitHub({"o/r": [r]}))[0].body == "a\nb"


def test_clip_marks_truncation():
    assert clip("short") == "short"
    long = clip("x" * (MAX_BODY_CHARS + 5))
    assert long.endswith("[release notes truncated]") and len(long) < MAX_BODY_CHARS + 40


def test_state_round_trip_and_cap(tmp_path):
    s = State()
    assert not s.known("a/b")
    s.mark("a/b", range(500))
    assert len(s.seen("a/b")) == 200 and 499 in s.seen("a/b") and 0 not in s.seen("a/b")
    p = tmp_path / "s.json"
    s.save(str(p))
    assert State.load(str(p)).seen("a/b") == s.seen("a/b")
    assert State.load(str(tmp_path / "missing.json")).data == {}
    assert json.loads(p.read_text())["a/b"][-1] == 499


def test_quote_matching_ignores_markdown_case_and_whitespace():
    assert quote_in_notes("bump pypdf to 6.16.2 for SECURITY  vulnerability", BODY)
    assert not quote_in_notes("Bump numpy to 2.0 for security vulnerability", BODY)
    assert not quote_in_notes("fix", BODY)  # too short to count as evidence


def test_ground_drops_invented_quotes():
    rel = Release(repo="o/r", id=1, tag="v1", body=BODY)
    good = finding("security", "Bump `pypdf` to 6.16.2 for security vulnerability")
    fake = finding("breaking", "The whole API was rewritten and everything breaks")
    kept, dropped = ground(Analysis(findings=[good, fake]), rel)
    assert kept == [good] and dropped == 1


def test_alert_policy():
    assert needs_alert([finding("breaking", "x" * 20)])
    assert needs_alert([finding("security", "x" * 20)])
    assert not needs_alert([finding("deprecation", "x" * 20)])
    assert not needs_alert([])
    assert needs_alert([finding("deprecation", "x" * 20)], alert_on=("deprecation",))


def _item(failed=False, findings=None):
    rel = Release(repo="o/r", id=1, tag="v1", url="https://example.com/v1", body=BODY)
    return Item(release=rel, findings=findings or [], analysis_failed=failed)


def test_merge_notes_uses_writer_and_fills_gaps():
    a, b = _item(findings=[finding("security", "x" * 20, "Fixes a hole.")]), _item(failed=True)
    b.release = b.release.model_copy(update={"tag": "v2"})
    digest = Digest(notes=[Note(repo="o/r", tag="v1", headline="Writer headline", action="Upgrade")])
    notes = merge_notes([a, b], digest)
    assert notes[0].headline == "Writer headline"
    assert "analysed" in notes[1].headline
    assert merge_notes([a], None)[0].headline.startswith("SECURITY: Fixes a hole.")


def test_render_email_contains_quotes_and_links():
    item = _item(findings=[finding("breaking", "removal of the old executor", "Old executor is gone.")])
    subject, body = render_email([item], fallback_notes([item]))
    assert subject == "[release-watch] 1 release needs attention"
    assert '"removal of the old executor"' in body and "https://example.com/v1" in body


def test_subject_never_contains_newlines(monkeypatch):
    sent = {}

    class FakeSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def login(self, u, p): sent["login"] = (u, p)
        def send_message(self, m): sent["msg"] = m

    monkeypatch.setattr("relwatch.notify.smtplib.SMTP_SSL", FakeSMTP)
    send_email("hello\r\nBcc: evil@example.com", "body", env={"SMTP_USER": "me@example.com", "SMTP_PASSWORD": "pw"})
    msg = sent["msg"]
    assert "\n" not in msg["Subject"] and msg["Bcc"] is None and msg["To"] == "me@example.com"


def test_send_email_requires_credentials():
    with pytest.raises(RuntimeError, match="SMTP_USER"):
        send_email("s", "b", env={})


def test_watch_yaml_loads():
    from relwatch.__main__ import load_config
    cfg = load_config("watch.yaml")
    assert len(cfg.repos) == 4 and all("/" in r for r in cfg.repos) and cfg.alert_on == ("breaking", "security")
    assert not any("mcp" in r.lower() for r in cfg.repos)
