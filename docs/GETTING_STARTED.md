# Getting started

## Public reference, not agent installation

Use Python 3.11 or newer (CI tests 3.11, 3.12 and 3.13) and a fresh checkout. No tenant, tunnel, connector or signed-in browser is required for the synthetic run. This checkout does not install a live declarative agent.

## One-command run

```sh
pip install .
python examples/learning-cycle/run.py
python scripts/release_check.py
```

`pip install .` adds one dependency, `cryptography`, used only for Ed25519 receipts. Without it the lesson cycle still runs on the standard library and the Ed25519 tests are reported as skipped. The runner sets the module search path itself; no environment-wide PYTHONPATH change is needed.

## Running the tests

The tests are `unittest` test cases and need only the Python standard library. From the repository root:

```sh
python -m unittest discover -s tests -v
```

The same command works on PowerShell, macOS and Linux; no `PYTHONPATH` setting is needed, because the tests add `memory/` to the module path themselves. Because the tests are ordinary `unittest.TestCase` classes, pytest can also collect them (`pip install pytest`, then `python -m pytest`); CI runs both.

The Ed25519 tests need the `cryptography` package (`pip install .`) and are reported as skipped without it. Two tests (the POSIX file-mode refusal, and the symbolic-link refusal where a link cannot be created) are also reported as skipped where they do not apply, so a skip is visible instead of passing silently.

`tests/test_release_check.py` tests the release gate's workflow rule by running the gate inside throwaway repositories; it needs `git` on the path.

The front door has its own tests, which need Node 22 or newer instead of Python: `node --test --test-reporter=spec frontdoor/tests/frontdoor.test.mjs`.

Test wording about production refers to the isolated test guard, not inspection of an actual production database.

## Measuring coverage

```sh
pip install ".[dev]"
python -m coverage run -m unittest discover -s tests
python -m coverage report
```

Coverage is measured on branches as well as statements, over `memory/` only; the settings are in `pyproject.toml`. `report` fails if the total is below the threshold set there. The figure depends on the platform: the POSIX file-mode test, and the symbolic-link test where a link cannot be created, are skipped, and the lines they exercise then count as not covered. CI prints the table for each Python version and operating system in the job summary.

## Before integrating

Read [API contracts](API_REFERENCE.md), [limitations](EVIDENCE_AND_LIMITATIONS.md) and [security](../SECURITY.md). `helo_memory.initialize()` creates the complete schema on a new path and refuses an existing one. Lesson writes require an explicit non-default database, an evidence root, and a receipt key in the environment (`HELO_RECEIPT_HMAC_KEYS_JSON`, `HELO_RECEIPT_HMAC_KEY_HEX` or `HELO_RECEIPT_ED25519_PUBLIC_KEYS_JSON`); without a key every write fails closed. There is no authenticated gateway or outcome verifier here.
