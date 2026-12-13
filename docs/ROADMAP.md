# Roadmap: proposed work, not shipped capability

## Done since the first public tree

- Complete schema from `initialize()`, with no test-only patches.
- Receipt authentication: HMAC-SHA256 with rotation and Ed25519 with pinned keys, with a tampered-receipt test.
- Database path refusal (symbolic links and reparse points, on every open) and, on POSIX, the permission refusal on read-write opens; Windows key-protection and ACL provisioning scripts.
- `unittest` suites with shared fixtures; a test matrix on Python 3.11 to 3.13, Ubuntu and Windows, with branch coverage and a floor, a run with the oldest supported `cryptography` and a run with none; Node tests for the front door.
- Hardened workflows (pinned actions, per-job permissions) and a gate rule that keeps them so.
- Packaging checks and a release workflow with build provenance; its attestation step has not run yet (see [releasing](RELEASING.md)).
- A [threat model](THREAT_MODEL.md), [design decisions](DESIGN_DECISIONS.md), an [API reference](API_REFERENCE.md) checked against the code, and a [docs index](README.md).

## Stronger negative tests

A test for each rejection code that no test names yet (the code table in the [API reference](API_REFERENCE.md) says which), ambiguous retrieval, evidence-hash mismatch, transaction rollback and boundary-path cases, and fixes for the defects listed in the [threat model](THREAT_MODEL.md) (L1 to L11). Acceptance: each is a named test that passes on Windows and Ubuntu. The unit tests are named but do not yet produce a machine-readable report.

## Independent outcome verification

Design and test a verifier that judges the business outcome separately from the receipt producer. Acceptance: self-reported success from a valid key holder is not enough to keep or promote a lesson. Production activation is not enabled by changing a label or bypassing the default-path guard.

## Operational packaging

Only after outcome verification exists: a clean deployment route with sanitized configuration templates and independent install evidence, tied to exact revisions.

## Public quality

Keep runnable examples, source-linked API documentation, honest evidence limits and publication checks current.
