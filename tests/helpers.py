from relwatch.models import Analysis, Digest, Finding, Note


def raw(id, tag, body="notes", prerelease=False, draft=False):
    return {"id": id, "tag_name": tag, "name": tag, "html_url": f"https://github.com/o/r/releases/tag/{tag}",
            "published_at": "2026-12-01T00:00:00Z", "body": body, "prerelease": prerelease, "draft": draft}


class FakeGitHub:
    """Serves a mutable list of raw releases per repo."""

    def __init__(self, data=None, fail=()):
        self.data = data or {}
        self.fail = set(fail)

    def __call__(self, url):
        repo = url.split("/repos/")[1].split("/releases")[0]
        if repo in self.fail:
            raise OSError("boom")
        return list(self.data.get(repo, []))


class Recorder:
    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    def __call__(self, subject, body):
        if self.fail:
            raise RuntimeError("smtp down")
        self.sent.append((subject, body))


def finding(kind, evidence, summary="s"):
    return Finding(kind=kind, summary=summary, evidence=evidence)


def scripted(by_tag):
    """An analyzer that returns canned findings by release tag (or raises if the value is an Exception)."""
    def analyze(release):
        v = by_tag.get(release.tag, [])
        if isinstance(v, Exception):
            raise v
        return Analysis(findings=v)
    return analyze


def echo_writer(items):
    return Digest(notes=[Note(repo=i.release.repo, tag=i.release.tag, headline=f"H {i.release.tag}", action="A")
                         for i in items])
