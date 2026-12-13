# Synthetic learning-cycle example

Run `python examples/learning-cycle/run.py` from the repository root. The runner sets the module path and runs the lesson-workflow and receipt-authentication tests with a verbose line per test, then exits nonzero if any test fails. The lesson cycle needs only the Python 3.11 standard library; the Ed25519 tests need the `cryptography` package (`pip install .`) and are reported as skipped without it.

The tests create temporary synthetic stores and HMAC-signed fixture receipts. They exercise tampered-receipt refusal, recording, exact retrieval, duplicate and foreign-identity refusal, feedback, suspension and replay refusal, then Ed25519 signing, tamper detection and HMAC key rotation. No live agent or production store is contacted.

The receipts are signed with a test key, so their acceptance demonstrates the authentication logic, not that a real caller produced them or that a real task succeeded. The seed-database test refers to a temporary redirected test database. To run every test, including the tests of the release gate, use `python -m unittest discover -s tests -v`. See [learning lifecycle](../../docs/LEARNING_LIFECYCLE.md) and [limitations](../../docs/EVIDENCE_AND_LIMITATIONS.md).
