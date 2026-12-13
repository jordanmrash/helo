# Contributing to Helo

Helo is a small reference implementation. Contributions should keep it small, exact and honest about its limits.

## Local validation

```sh
pip install .
python -m unittest discover -s tests -v
python scripts/release_check.py
```

A change to recording, retrieval, feedback or receipt authentication needs both an accepted and a refused synthetic case in `tests/`, written as `unittest` test cases (see `tests/helo_support.py` for the shared fixtures). Keep test data in temporary directories; never point a test at a real database.

## Pull requests

Describe the problem, the changed files, the command you ran and what it printed. Pull requests to `main` need passing checks and signed commits. Do not describe a synthetic pass as live or production evidence.

## Public data

Use fictional fixtures only. Keep databases, keys, conversations, operation records, tenant settings and machine-specific paths out of the repository. The release gate checks selected patterns only; review your diff yourself.

See [security](SECURITY.md) for reporting vulnerabilities.
