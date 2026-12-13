# Evidence and limitations

## Reproducible public evidence

Run `python -m unittest discover -s tests -v` for every test, `python examples/learning-cycle/run.py` for the lesson-workflow and receipt-authentication tests alone, or `python scripts/release_check.py` for the release gate. All of them use isolated, synthetic data; none tests a live Microsoft 365 agent.

## Previously observed outside this repository

- A published Helo conversation retrieved active memory observations.
- A separate session wrote candidate memories to an inbox, and an independent SQLite readback confirmed four pending records.
- Local regression suites tested duplicate rejection, retrieval, feedback and suspension.

These observations are not reproducible from this repository alone. Operational logs and real data are intentionally excluded.

## What is now established in code

Receipts are authenticated (HMAC-SHA256 with rotation, or Ed25519 with pinned public keys); a tampered or unknown-key receipt is refused. The initializer creates the complete schema. Database paths that are links or reparse points are refused on every open, and on POSIX a permissive existing database is refused when it is opened read-write.

## Production boundary

Authentication establishes who produced a receipt. Nothing here independently verifies that the reported correction or failure actually happened, so autonomous production lesson activation remains disabled. Process exit code zero does not prove task success. Windows deployments also need the NTFS ACL and key-protection steps in [security](../SECURITY.md); Python file modes are not a Windows authorization boundary.

## Disclosure policy

Only synthetic test inputs and sanitized code are publishable. Never commit production databases, conversations, operation records, keys, tunnel endpoints or organization-specific settings.
