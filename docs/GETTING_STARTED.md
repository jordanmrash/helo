# Getting started

## Public reference, not agent installation

Use Python 3.11 and a fresh checkout. No tenant, tunnel, connector or signed-in browser is required for the synthetic run. This checkout does not install a live declarative agent.

## One-command run

```sh
pip install .
python examples/learning-cycle/run.py
python scripts/release_check.py
```

`pip install .` adds one dependency, `cryptography`, used only for Ed25519 receipts. Without it the lesson cycle still runs on the standard library and the Ed25519 suite is reported as skipped. The runner sets the module search path itself; no environment-wide PYTHONPATH change is needed.

## Direct regression run

On PowerShell:

```powershell
$env:PYTHONPATH="memory"
python tests/test_lean_workflow.py
python tests/test_security_controls.py
```

On macOS/Linux:

```sh
PYTHONPATH=memory python3 tests/test_lean_workflow.py
python3 tests/test_security_controls.py
```

Each test prints named aggregate outcomes and exits nonzero if an assertion fails. Wording about production refers to the isolated test guard, not inspection of an actual production database.

## Before integrating

Read [API contracts](API_REFERENCE.md), [limitations](EVIDENCE_AND_LIMITATIONS.md) and [security](../SECURITY.md). `helo_memory.initialize()` creates the complete schema on a new path and refuses an existing one. Lesson writes require an explicit non-default database, an evidence root, and a receipt key in the environment (`HELO_RECEIPT_HMAC_KEYS_JSON`, `HELO_RECEIPT_HMAC_KEY_HEX` or `HELO_RECEIPT_ED25519_PUBLIC_KEYS_JSON`); without a key every write fails closed. There is no authenticated gateway or outcome verifier here.
