# Release checks and evidence

Run `python scripts/release_check.py` from the repository root after `pip install .`. Add `--json results.json` to keep a machine-readable report. Python 3.11 is the baseline. The gate performs no network requests.

## What the gate observes

- Tracked and non-ignored files: forbidden database, key, log and secret artifact names, plus selected user-path, tunnel and credential patterns.
- Markdown: existence of relative link targets, excluding fragment anchors and external URLs.
- Source: Python AST and JSON parsing.
- Runtime: the lesson-cycle regression and the receipt-authentication regression.

A green result is a statement about those checks, not proof that every disclosure pattern is absent. The scanner is deliberately narrow; it does not replace manual review.

## CI

Two workflows run on every push and pull request. `public-depth.yml` runs this gate on Windows and Ubuntu. `security.yml` runs the regression with Bandit, Gitleaks and a generated-artifact check; `codeql.yml` adds CodeQL. Inspect the pull request checks for actual results; a workflow file is not evidence that it passed. Live platform tests and outcome verification are outside CI.
