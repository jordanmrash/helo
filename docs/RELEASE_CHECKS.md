# Release checks and evidence

Run `python scripts/release_check.py` from the repository root after `pip install .`. Add `--json results.json` to keep a machine-readable report. Python 3.11 is the baseline. The gate performs no network requests.

## What the gate observes

- Tracked and non-ignored files: forbidden database, key, log and secret artifact names, plus selected user-path, tunnel and credential patterns.
- Markdown: existence of relative link targets, excluding fragment anchors and external URLs.
- Source: Python AST and JSON parsing.
- Workflows (`.github/workflows/`): every external action is pinned to a full 40-character commit hash with the version in a comment, every job declares its own `permissions`, and no workflow uses the `pull_request_target` trigger. These are text checks, not a workflow linter; they do not judge whether the permissions a job asks for are the right ones.
- Documentation: every page in `docs/` is linked from `docs/README.md`, every rejection code in `memory/` appears in `docs/API_REFERENCE.md`, and every code listed there still exists in `memory/`. These are text checks; they do not read the prose around the codes.
- Runtime: `examples/learning-cycle/run.py`, which runs the lesson-workflow and receipt-authentication tests.

## Tests

`python -m unittest discover -s tests -v` runs every test, with the standard library alone (the Ed25519 tests are skipped without `cryptography`). The tests are `unittest` test cases, so `python -m pytest` collects them too; CI runs both. `tests/test_release_check.py` tests the workflow rule above: it builds throwaway repositories, runs the gate in them, and checks that an unpinned action, a hash without a version comment, an abbreviated hash, a job without permissions, a `pull_request_target` trigger and a workflow with no jobs are refused, that local `./` actions are allowed, and that this repository's own workflows pass. It does not test the gate's disclosure-pattern, link or syntax checks. `tests/test_documentation_rules.py` tests the two documentation rules the same way, and `tests/test_api_reference.py` checks the API reference against the real code: every public function's signature, the code table's "Named in a test" column, and that every test name quoted in the docs exists.

`node --test --test-reporter=spec frontdoor/tests/frontdoor.test.mjs` runs the tests for `frontdoor/frontdoor.mjs` (Node 22 or newer, no packages). [The front door](FRONT_DOOR.md) lists what they cover and what they do not.

A green result is a statement about those checks, not proof that every disclosure pattern is absent. The scanner is deliberately narrow; it does not replace manual review.

## CI

Six workflows run on pull requests and pushes to `main`; CodeQL also runs weekly. `dependency-review.yml` runs on pull requests only. `release.yml` runs when a version tag is pushed ([releasing](RELEASING.md)). Each denies all token permissions by default and each job asks only for what it needs: `contents: read` for the gate, the regression, the test matrix, the front-door tests, the package build and the dependency review, plus `pull-requests: read` for the secret scan and `security-events: write` for CodeQL. Checkouts do not persist the token. Actions are pinned to commit hashes; Dependabot proposes updates weekly, with the action updates grouped into one pull request.

`public-depth.yml` runs this gate on Windows and Ubuntu. `security.yml` runs the regression with Bandit, Gitleaks and a generated-artifact check; `codeql.yml` adds CodeQL. `tests.yml` runs the unit tests under branch coverage on Python 3.11, 3.12 and 3.13, on Ubuntu and on Windows, and adds two jobs: one installs the oldest `cryptography` the package declares (44), the other installs no `cryptography` at all, which is the standard-library-only path. Each matrix job writes its coverage table to the job summary and fails if total coverage is below the threshold in `pyproject.toml`. Coverage is measured by coverage.py inside the job; no external coverage service is used. `frontdoor.yml` runs the Node tests for the front door on Node 22 and 24, on Ubuntu and on Windows. `package.yml` builds the source distribution and the wheel on Ubuntu and on Windows with Python 3.11 and 3.13 and runs `scripts/check_dist.py` on them (see Packaging below). Inspect the pull request checks for actual results; a workflow file is not evidence that it passed. Live platform tests and outcome verification are outside CI.

## Packaging

`scripts/check_dist.py` checks the files that `python -m build` produces. `package.yml` runs it on every pull request and push, and `release.yml` runs it before a release. It checks that:

- there is exactly one wheel and one source distribution, named for the version in `pyproject.toml`;
- the wheel holds exactly the four declared modules and its metadata, and nothing else;
- no member of either file looks like a database, key, log or secret file, or has an absolute path or a `..` in it;
- the source distribution holds the sources, tests, docs, workflows, licence and changelog, so that its own tests can run;
- the wheel's metadata matches `pyproject.toml` (name, version, Python requirement, licence expression, classifiers, project URLs and dependency range), includes a long description and carries no e-mail address;
- every classifier is a valid trove classifier (the package workflow requires `trove-classifiers` to be installed, so this check cannot be skipped there);
- on a release, the tag is `v` plus the package version and `CHANGELOG.md` has a section for it.

With `--smoke` it also installs the wheel into a fresh virtual environment, without `PYTHONPATH` or pip install-location settings, and from another directory imports the four modules from the installed copy, initializes a database, and verifies one signed receipt and rejects a tampered one. With `--sdist-tests` it unpacks the source distribution and runs its tests. `twine check --strict` also runs on both files.

`tests/test_packaging_tools.py` tests the static checks on synthetic wheels and source distributions: a database file, a key file, a test file in the wheel, an unsafe path, a version or dependency mismatch, an e-mail address, a missing file in the source distribution, a wrong tag and a changelog without the version are each shown to be refused. The install and source-distribution-test steps need network access and are exercised by `package.yml`, not by unit tests.

`MANIFEST.in` decides what the source distribution contains. Setuptools also adds a generated `setup.cfg` and an egg-info folder to it, which the checker allows.

## Not configured

- **Dependency review is advisory and narrow.** `dependency-review.yml` runs GitHub's dependency-review action on pull requests and fails on a newly added dependency with a known vulnerability of moderate severity or worse. It looks only at changes to declared dependencies, so the build tools installed in CI are outside it, and it is not one of the required checks (that is a repository setting). It depends on the repository's dependency graph, which returned `403` and `404` from its API in December 2026 and was available after the maintainer enabled Dependabot alerts that month. Dependabot alerts and security updates are repository settings, not code, and can be switched off.
- **Hash-pinned Python dependencies.** `cryptography` is constrained to a version range, not pinned to hashes.
- **Pinned build tools.** `build`, `twine`, `trove-classifiers` and setuptools are installed at their latest versions in CI. A release's provenance attestation records the workflow run, not those versions.
- **Reproducible builds.** Two builds of the same commit are not compared.
- **Publishing to PyPI.** Nothing is published. [Releasing](RELEASING.md) says what that would need.
