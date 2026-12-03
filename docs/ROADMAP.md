# Roadmap: proposed work, not shipped capability

## Done since the first public tree

- Complete schema from `initialize()`, with no test-only patches.
- Receipt authentication: HMAC-SHA256 with rotation and Ed25519 with pinned keys, with a tampered-receipt test.
- Database path and permission refusal; Windows key-protection and ACL provisioning scripts.

## Stronger negative tests

Ambiguous retrieval, transaction rollback and boundary-path cases. Acceptance: named positive and negative results in a machine-readable report, reproducible on Windows and Ubuntu.

## Independent outcome verification

Design and test a verifier that judges the business outcome separately from the receipt producer. Acceptance: self-reported success from a valid key holder is not enough to keep or promote a lesson. Production activation is not enabled by changing a label or bypassing the default-path guard.

## Operational packaging

Only after outcome verification exists: a clean deployment route with sanitized configuration templates and independent install evidence, tied to exact revisions.

## Public quality

Keep runnable examples, source-linked API documentation, honest evidence limits and publication checks current.
