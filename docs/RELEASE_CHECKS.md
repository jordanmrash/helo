# Release checks and evidence

Run `python scripts/release_check.py` from the repository root after `pip install .`. Add `--json results.json` to keep a machine-readable report. Python 3.11 is the baseline. The gate performs no network requests.

## What the gate observes

- Tracked and non-ignored files: forbidden database, key, log and secret artifact names, plus selected user-path, tunnel and credential patterns.
- Markdown: existence of relative link targets, excluding fragment anchors and external URLs.
- Source: Python AST and JSON parsing.
- Workflows (`.github/workflows/`): every external action is pinned to a full 40-character commit hash with the version in a comment, every job declares its own `permissions`, and no workflow uses the `pull_request_target` trigger. These are text checks, not a workflow linter; they do not judge whether the permissions a job asks for are the right ones.
- Runtime: `examples/learning-cycle/run.py`, which runs the lesson-workflow and receipt-authentication tests.

## Tests

`python -m unittest discover -s tests -v` runs every test, with the standard library alone (the Ed25519 tests are skipped without `cryptography`). The tests are `unittest` test cases, so `python -m pytest` collects them too; CI runs both. `tests/test_release_check.py` tests the workflow rule above: it builds throwaway repositories, runs the gate in them, and checks that an unpinned action, a hash without a version comment, an abbreviated hash, a job without permissions, a `pull_request_target` trigger and a workflow with no jobs are refused, that local `./` actions are allowed, and that this repository's own workflows pass. It does not test the gate's other checks.

`node --test --test-reporter=spec frontdoor/tests/frontdoor.test.mjs` runs the tests for `frontdoor/frontdoor.mjs` (Node 22 or newer, no packages). [The front door](FRONT_DOOR.md) lists what they cover and what they do not.

A green result is a statement about those checks, not proof that every disclosure pattern is absent. The scanner is deliberately narrow; it does not replace manual review.

## CI

Five workflows run on pull requests and pushes to `main`; CodeQL also runs weekly. Each denies all token permissions by default and each job asks only for what it needs: `contents: read` for the gate, the regression, the test matrix and the front-door tests, plus `pull-requests: read` for the secret scan and `security-events: write` for CodeQL. Checkouts do not persist the token. Actions are pinned to commit hashes; Dependabot proposes updates weekly, with the action updates grouped into one pull request.

`public-depth.yml` runs this gate on Windows and Ubuntu. `security.yml` runs the regression with Bandit, Gitleaks and a generated-artifact check; `codeql.yml` adds CodeQL. `tests.yml` runs the unit tests under branch coverage on Python 3.11, 3.12 and 3.13, on Ubuntu and on Windows, and adds two jobs: one installs the oldest `cryptography` the package declares (44), the other installs no `cryptography` at all, which is the standard-library-only path. Each matrix job writes its coverage table to the job summary and fails if total coverage is below the threshold in `pyproject.toml`. Coverage is measured by coverage.py inside the job; no external coverage service is used. `frontdoor.yml` runs the Node tests for the front door on Node 22 and 24, on Ubuntu and on Windows. Inspect the pull request checks for actual results; a workflow file is not evidence that it passed. Live platform tests and outcome verification are outside CI.

## Not configured

- **Dependency review on pull requests.** GitHub's dependency-review action needs the repository's dependency graph. When this was checked in December 2026, the graph's API returned `403 Forbidden` and the SBOM endpoint `404`, so the check would fail rather than report. Enabling the dependency graph is a repository setting, not a code change.
- **Hash-pinned Python dependencies.** `cryptography` is constrained to a version range, not pinned to hashes.
