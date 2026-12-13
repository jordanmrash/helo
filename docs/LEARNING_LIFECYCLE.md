# Synthetic learning lifecycle

## Scenario

A fictional Helo lesson applies to one exact six-field key. The tests sign synthetic operation receipts with a test HMAC key and use an isolated temporary database. The receipts are fixtures, not real execution evidence.

## The sequence, and the test behind each step

Each step is a named test in `tests/test_lean_workflow.py`. The unit tests, not the example's output, are the evidence, and a check fails if a test name quoted in these docs does not exist.

1. A lesson whose failure receipt was altered after signing is refused (`RECEIPT_AUTHENTICATION_FAILED`): `test_tampered_receipt_is_rejected`.
2. A write without an explicit isolated database and root is refused (`PRODUCTION_WRITES_DISABLED`): `test_write_without_an_explicit_database_is_refused`.
3. A lesson with valid receipts is recorded and retrieved by its exact key: `test_lesson_is_recorded_and_found_by_exact_key`.
4. Recording the same active applicability key is refused as a duplicate (`DUPLICATE_LESSON`): `test_duplicate_lesson_is_rejected`.
5. A correction receipt issued for another agent is refused (`AGENT_IDENTITY_UNVERIFIED`): `test_receipt_issued_for_another_agent_is_rejected`.
6. Two distinct failure-feedback operations are recorded and suspend the lesson: `test_two_verified_failures_suspend_the_lesson`.
7. The suspended lesson is no longer returned by exact lookup: `test_suspended_lesson_is_not_returned`.
8. Replaying a feedback operation is refused: `test_replayed_feedback_operation_is_rejected`. The refusal carries SQLite's own message rather than a code (see the [API reference](API_REFERENCE.md)).
9. SQLite integrity is checked after the workflow (`test_database_integrity_check_passes_after_the_workflow`); on POSIX a group- or world-readable database is refused when it is opened read-write (`test_permissive_file_mode_is_refused`); a symbolic-link database path is refused where the platform allows creating one (`test_symbolic_link_database_is_refused`).
10. The temporary seed store is confirmed untouched: `test_seed_database_stays_blank_when_the_workflow_writes`.

`tests/test_security_controls.py` then checks Ed25519 signing (`test_signed_receipt_verifies`), tamper refusal (the `test_tampered_receipt_is_rejected` in `Ed25519ReceiptTests`) and HMAC key rotation (`test_receipt_signed_with_the_new_key_verifies`). Run `python -m unittest discover -s tests -v` to see every test by name, or [the example](../examples/learning-cycle/README.md) to run the two lesson suites.

## What the sequence means

The reference code can preserve and withdraw a procedural lesson under its declared conditions, and it refuses evidence that was forged or altered. It does not prove that the original correction fixed a real task, or that a deployed agent used the lesson. The labels `verified_success` and `verified_failure` come from the receipt producer, not from an independent evaluation.

## Proposed next evidence

Negative fixtures for ambiguous lookup, evidence-hash mismatch and transaction rollback, a test for each rejection code that no test names yet (the [API reference](API_REFERENCE.md) code table says which), and then an integration whose outcomes are evaluated independently of the producer. Those are roadmap items, not claims about this demonstration.
