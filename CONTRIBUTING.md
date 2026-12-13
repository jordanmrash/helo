# Contributing to Helo

Helo is a small reference implementation. Contributions should keep it small, exact and honest about its limits.

## Local validation

```sh
pip install .
python -m unittest discover -s tests -v
python scripts/release_check.py
```

A change to recording, retrieval, feedback or receipt authentication needs both an accepted and a refused synthetic case in `tests/`, written as `unittest` test cases (see `tests/helo_support.py` for the shared fixtures). Keep test data in temporary directories; never point a test at a real database. CI also runs the tests under branch coverage on Python 3.11 to 3.13 on Ubuntu and Windows and fails if coverage drops below the threshold in `pyproject.toml`. To check locally, install the dev extra (`pip install ".[dev]"`), then run `python -m coverage run -m unittest discover -s tests` followed by `python -m coverage report`. A change to `frontdoor/` must also pass its Node tests (Node 22 or newer): `node --test --test-reporter=spec frontdoor/tests/frontdoor.test.mjs`.

## Pull requests

Describe the problem, the changed files, the command you ran and what it printed. Pull requests to `main` need passing checks and signed commits. Do not describe a synthetic pass as live or production evidence.

## Public data

Use fictional fixtures only. Keep databases, keys, conversations, operation records, tenant settings and machine-specific paths out of the repository. The release gate checks selected patterns only; review your diff yourself.

Packaging changes (`pyproject.toml`, `MANIFEST.in`) are checked in CI: the package workflow builds the source distribution and the wheel and runs `scripts/check_dist.py` on them. To try that locally, install the release extra (`pip install ".[release]"`), then run `python -m build --outdir dist` and `python scripts/check_dist.py dist --require-trove --smoke --sdist-tests`. [Releasing](docs/RELEASING.md) says how releases are made.

Documentation that describes the code is checked. The release gate fails if a rejection code in `memory/` is missing from the API reference, and `tests/test_api_reference.py` checks the reference's function signatures, its code table and the test names the docs quote. If you add or change a function, a rejection code or a test that names one, update the [API reference](docs/API_REFERENCE.md) in the same pull request, and link any new page in `docs/` from the [docs index](docs/README.md).

See [security](SECURITY.md) for reporting vulnerabilities.
