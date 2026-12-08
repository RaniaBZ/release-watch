"""Does the analyst find breaking changes and security fixes in real release notes?

21 real releases, labelled by hand (eval/cases.jsonl). Compared with a keyword baseline.

    pip install -e .
    export OPENAI_API_KEY=...        # set in your own shell
    python eval/run_eval.py --out eval/results/analyst_gpt-4.1-mini.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

from relwatch.grounding import ground
from relwatch.models import Analysis, Release

CASES = Path(__file__).with_name("cases.jsonl")
KEYWORDS = {"breaking": re.compile(r"breaking", re.I),
            "security": re.compile(r"security|cve|vulnerab|ghsa", re.I)}


def load_cases(path=CASES) -> list[dict]:
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def to_release(c: dict) -> Release:
    return Release(repo=c["repo"], id=0, tag=c["tag"], name=c["name"], url=c["url"], body=c["body"])


def keyword_predict(c: dict) -> dict:
    return {k: bool(rx.search(c["body"])) for k, rx in KEYWORDS.items()}


def analyst_predict(analyzer, c: dict) -> dict:
    rel = to_release(c)
    analysis = analyzer(rel)
    kept, dropped = ground(analysis, rel)
    lost = [f.model_dump() for f in analysis.findings if f not in kept]  # kept for diagnosis only
    return {"dropped_findings": lost, "breaking": any(f.kind == "breaking" for f in kept),
            "security": any(f.kind == "security" for f in kept),
            "dropped": dropped, "findings": [f.model_dump() for f in kept]}


def score(preds: dict[str, dict], cases: list[dict]) -> dict:
    out = {}
    for kind in ("breaking", "security"):
        tp = fp = fn = tn = 0
        for c in cases:
            gold = c["label"][kind]
            if gold is None:  # ambiguous in the notes: not scored
                continue
            p = preds[c["id"]][kind]
            tp += gold and p
            fp += (not gold) and p
            fn += gold and (not p)
            tn += (not gold) and (not p)
        prec = tp / (tp + fp) if tp + fp else None
        rec = tp / (tp + fn) if tp + fn else None
        out[kind] = {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": prec, "recall": rec}
    return out


def evaluate(analyzer, cases: list[dict]) -> dict:
    llm, base, rows = {}, {}, []
    for c in cases:
        try:
            llm[c["id"]] = analyst_predict(analyzer, c)
        except Exception as e:  # a failed call counts as "found nothing"
            llm[c["id"]] = {"breaking": False, "security": False, "dropped": 0, "findings": [], "error": str(e)}
        base[c["id"]] = keyword_predict(c)
        p = llm[c["id"]]
        ok = all(c["label"][k] is None or c["label"][k] == p[k] for k in ("breaking", "security"))
        rows.append({"id": c["id"], "repo": c["repo"], "tag": c["tag"], "ok": ok, "gold": c["label"],
                     "pred": {"breaking": p["breaking"], "security": p["security"]}, "dropped": p["dropped"],
                     "dropped_findings": p.get("dropped_findings", [])})
    return {"cases": len(cases), "analyst": score(llm, cases), "keyword_baseline": score(base, cases),
            "dropped_ungrounded_quotes": sum(p["dropped"] for p in llm.values()),
            "errors": sum(1 for p in llm.values() if "error" in p),
            "all_correct": sum(r["ok"] for r in rows), "rows": rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-4.1-mini")
    ap.add_argument("--out")
    ap.add_argument("--only", help="comma-separated case ids")
    a = ap.parse_args()
    if not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in your environment first (do not paste it into chat or files).")
    from relwatch.crew import CrewAnalyzer

    cases = load_cases()
    if a.only:
        keep = set(a.only.split(","))
        cases = [c for c in cases if c["id"] in keep]
    analyzer = CrewAnalyzer(a.model)
    res = evaluate(analyzer, cases)
    res["model"] = a.model
    res["tokens_in"], res["tokens_out"] = analyzer.tokens_in, analyzer.tokens_out
    for r in res["rows"]:
        print(("ok  " if r["ok"] else "MISS"), r["id"], r["repo"].split("/")[1], r["tag"], "gold", r["gold"], "pred", r["pred"])
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=2))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, indent=2))
        print("saved", a.out)


if __name__ == "__main__":
    main()
