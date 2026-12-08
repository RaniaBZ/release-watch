from __future__ import annotations

import argparse
import sys

import yaml

from .notify import send_email
from .pipeline import Config, run
from .state import State


def load_config(path: str) -> Config:
    with open(path, encoding="utf-8") as f:
        d = yaml.safe_load(f)
    return Config(repos=list(d["repos"]), alert_on=tuple(d.get("alert_on", ("breaking", "security"))),
                  include_prereleases=bool(d.get("include_prereleases", False)),
                  max_per_repo=int(d.get("max_per_repo", 10)), model=d.get("model", "gpt-4.1-mini"))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="relwatch")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="check for new releases and email if something matters")
    r.add_argument("--config", default="watch.yaml")
    r.add_argument("--state", default="state.json")
    r.add_argument("--dry-run", action="store_true", help="print the email instead of sending it")
    sub.add_parser("test-email", help="send a one-line test email")
    a = p.parse_args(argv)

    if a.cmd == "test-email":
        send_email("[release-watch] test", "If you can read this, email alerts work.")
        print("sent")
        return 0

    from .crew import CrewAnalyzer, CrewWriter  # imported late: crewai is slow to load

    cfg = load_config(a.config)
    state = State.load(a.state)

    def notify(subject: str, body: str) -> None:
        if a.dry_run:
            print(f"--- DRY RUN (not sent) ---\nSubject: {subject}\n\n{body}")
        else:
            send_email(subject, body)

    analyzer = CrewAnalyzer(cfg.model)
    rep = run(cfg, state, analyzer, CrewWriter(cfg.model), notify)
    if not a.dry_run:
        state.save(a.state)
    print(f"repos baselined: {rep.baselined or '-'} | new: {rep.new_releases} | alerted: {rep.alerted} | "
          f"quiet: {rep.quiet} | dropped (quote not in notes): {rep.dropped_ungrounded} | "
          f"analysis failures: {rep.analysis_failures} | tokens in/out: {analyzer.tokens_in}/{analyzer.tokens_out}")
    for e in rep.errors:
        print("ERROR", e, file=sys.stderr)
    return 1 if rep.errors and rep.new_releases == 0 and not rep.baselined else 0


if __name__ == "__main__":
    raise SystemExit(main())
