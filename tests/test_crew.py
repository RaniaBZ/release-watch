import relwatch.crew as crew
from relwatch.models import Finding, Item, Release

REL = Release(repo="o/r", id=1, tag="v1", body="### Bug Fixes\n- Fix a thing")


def llm():
    return crew.LLM(model="openai/gpt-4.1-mini", api_key="not-a-real-key", temperature=0)


def test_agents_have_no_tools_and_cannot_delegate():
    for build in (crew.build_analyst, crew.build_writer):
        a = build(llm())
        assert a.tools == [] and a.allow_delegation is False


def test_analyst_prompt_wraps_notes_as_untrusted_data_and_requests_structure():
    a = crew.build_analyst(llm())
    t = crew.analyst_task(a, REL)
    assert "<release_notes>" in t.description and "untrusted" in t.description
    assert "Fix a thing" in t.description and t.output_pydantic.__name__ == "Analysis"


def test_long_notes_are_clipped_in_the_prompt():
    big = REL.model_copy(update={"body": "x" * 50_000})
    t = crew.analyst_task(crew.build_analyst(llm()), big)
    assert len(t.description) < 20_000 and "truncated" in t.description


def test_writer_sees_findings_but_not_raw_release_notes():
    item = Item(release=REL.model_copy(update={"body": "SECRET RAW BODY"}),
                findings=[Finding(kind="security", summary="Fixes a hole.", evidence="quote quote quote")])
    t = crew.writer_task(crew.build_writer(llm()), [item])
    assert "Fixes a hole." in t.description and "SECRET RAW BODY" not in t.description
    assert t.output_pydantic.__name__ == "Digest"
