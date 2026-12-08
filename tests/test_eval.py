import json

import run_eval as ev
from relwatch.grounding import quote_in_notes
from relwatch.models import Analysis, Finding

CASES = ev.load_cases()


def test_case_file_is_valid_and_labels_are_grounded_in_the_notes():
    assert len(CASES) == 21 and len({c["id"] for c in CASES}) == 21
    for c in CASES:
        assert set(c["label"]) == {"breaking", "security"} and c["body"] and c["url"].startswith("https://")
        positive = c["label"]["breaking"] or c["label"]["security"]
        assert bool(c["evidence"]) == bool(positive), c["id"]
        if c["evidence"]:
            assert quote_in_notes(c["evidence"], c["body"]), c["id"]


def test_dataset_mix():
    assert sum(1 for c in CASES if c["label"]["breaking"]) == 3
    assert sum(1 for c in CASES if c["label"]["security"]) == 10
    assert sum(1 for c in CASES if not c["label"]["breaking"] and not c["label"]["security"]) == 8


def oracle(release):
    c = next(x for x in CASES if x["tag"] == release.tag and x["repo"] == release.repo)
    kinds = [k for k in ("breaking", "security") if c["label"][k]]
    if c["label"]["breaking"] is None:
        kinds.append("breaking")
    return Analysis(findings=[Finding(kind=k, summary="s", evidence=c["evidence"]) for k in kinds])


def test_a_perfect_analyst_scores_one():
    res = ev.evaluate(oracle, CASES)
    assert res["all_correct"] == 21 and res["dropped_ungrounded_quotes"] == 0
    for k in ("breaking", "security"):
        assert res["analyst"][k]["fp"] == 0 and res["analyst"][k]["fn"] == 0
    json.dumps(res)


def test_a_hallucinating_analyst_is_caught_by_grounding():
    def liar(release):
        return Analysis(findings=[Finding(kind="breaking", summary="s",
                                          evidence="this sentence does not exist in any release note")])
    res = ev.evaluate(liar, CASES)
    assert res["dropped_ungrounded_quotes"] == 21 and res["analyst"]["breaking"]["fp"] == 0


def test_a_failing_model_counts_as_finding_nothing():
    def broken(release):
        raise RuntimeError("down")
    res = ev.evaluate(broken, CASES)
    assert res["errors"] == 21 and res["analyst"]["breaking"]["recall"] == 0.0


def test_keyword_baseline_is_fooled_by_the_traps():
    base = ev.evaluate(oracle, CASES)["keyword_baseline"]
    # "Breaking Changes: None", "does not introduce a breaking change" and "instead of breaking restore"
    assert base["breaking"]["fp"] == 4 and base["breaking"]["fn"] == 1
    assert base["security"]["fp"] == 1  # "security-context" in a bug-fix title
