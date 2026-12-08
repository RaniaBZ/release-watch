# release-watch

A scheduled [CrewAI](https://github.com/crewAIInc/crewAI) crew that watches GitHub releases of the libraries you use and emails you only when a release has a **breaking change** or a **security fix**.

Runs daily on GitHub Actions. On a quiet day it sends nothing.

## How it works

1. Fetch new releases from the GitHub API for the repos in `watch.yaml`. The first run only records what already exists, so you do not get a flood of old releases.
2. **Analyst agent** reads each new release's notes and returns structured findings, each with an exact quote from the notes.
3. Code checks every quote against the notes and drops any finding the model cannot quote. The email decision is made in code from those verified findings, not by the model.
4. **Writer agent** turns the verified findings into short headlines and actions. If it fails, a plain digest is sent instead.
5. Email via SMTP. Releases are marked as seen only after the email is sent, so a failed send is retried the next day.

Both agents have no tools and cannot delegate. Release notes are wrapped as untrusted data, and the email address, subject and sending are handled by code.

## Evaluation

21 real releases from the four repos, labelled by hand (`eval/cases.jsonl`): 3 with breaking changes, 10 with security fixes, 8 with neither. Several are deliberate traps, such as a "Breaking Changes: None" heading or "does not introduce a breaking change".

| | breaking precision / recall | security precision / recall |
|---|---|---|
| Keyword search (`breaking`, `security`, `CVE`...) | 0.33 / 0.67 | 0.91 / 1.00 |
| Analyst agent (`gpt-4.1-mini`) | **1.00 / 1.00** | **1.00 / 0.90** |

20 of 21 releases were classified correctly, including every trap. The one miss is a security fix the model found but quoted inexactly, so the quote check dropped it. That is the trade-off: the check prevents invented alerts and can cost a little recall. Raw output is in `eval/results/`.

```bash
pip install -e .
export OPENAI_API_KEY=...        # set in your own shell
python eval/run_eval.py --out eval/results/analyst_gpt-4.1-mini.json
```

## Run it

```bash
pip install -e ".[dev]"
python -m pytest -q                                        # 32 tests, no network or keys
export OPENAI_API_KEY=...
python -m relwatch run --dry-run                           # prints the email instead of sending
```

To get real emails, set `SMTP_USER`, `SMTP_PASSWORD` (a Gmail app password) and optionally `ALERT_TO`, then check with `python -m relwatch test-email`.

To schedule it, fork the repo, add those as repository secrets together with `OPENAI_API_KEY`, and enable the `watch` workflow. State is kept on a `state` branch.

## Limitations

Labels come from one person reading the notes, and the set is small. The analyst's prompt rules were written after reading these same 21 releases, two of them name traps from the set, so the score is optimistic and needs a fresh held-out set. GitHub pauses scheduled workflows after 60 days without repository activity.

## License

MIT
