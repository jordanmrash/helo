# Synthetic learning lifecycle

## Scenario

A fictional Helo lesson applies to one exact six-field key. The test signs synthetic operation receipts with a test HMAC key and uses an isolated temporary database. The receipts are fixtures, not real execution evidence.

## Observed sequence in the shipped test

1. A lesson whose failure receipt was altered after signing is refused (`RECEIPT_AUTHENTICATION_FAILED`).
2. A write without explicit isolated database and root parameters is refused.
3. A lesson with valid receipts is recorded and retrieved by its exact key.
4. Recording the same active applicability key is refused as a duplicate.
5. A correction receipt issued for another agent is refused.
6. Two distinct failure-feedback operations are recorded.
7. The lesson is suspended and no longer returned by exact lookup.
8. Replaying a feedback operation is refused.
9. SQLite integrity is checked; on POSIX a world-readable database is refused; a symbolic-link database path is refused where the platform allows creating one.
10. The temporary seed store is confirmed untouched.

The second suite then checks Ed25519 signing, tamper refusal and HMAC key rotation. Run [the example](../examples/learning-cycle/README.md) to reproduce both. Output groups several assertions per line; it is not a per-assertion ledger.

## What the sequence means

The reference code can preserve and withdraw a procedural lesson under its declared conditions, and it refuses evidence that was forged or altered. It does not prove that the original correction fixed a real task, or that a deployed agent used the lesson. The labels `verified_success` and `verified_failure` come from the receipt producer, not from an independent evaluation.

## Proposed next evidence

Negative fixtures for ambiguous lookup and transaction rollback, then an integration whose outcomes are evaluated independently of the producer. Those are roadmap items, not claims about this demonstration.
