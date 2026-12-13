# Design decisions

This page explains why Helo's memory behaves the way it does. Each decision names the code that implements it and, where one exists, the check that covers it. The [threat model](THREAT_MODEL.md) says which of these have no automated check today.

## 1. Retrieval is exact-key only

**Decision.** A lesson is found only by a key made of six fields: `agent_id`, `scope`, `problem_signature`, `compatibility_contract`, `applicability` and `exceptions`. Every field must match exactly. There is no fuzzy, keyword or semantic fallback.

**Why.** A lesson changes what an agent does. A near match is a different situation that happens to look similar, and applying a lesson to it is the failure this design exists to prevent. When nothing matches exactly, returning nothing is the safe answer.

**What it costs.** Lessons are found less often, and the caller must be able to produce the same key it used when recording. That is deliberate; a caller that cannot say precisely when a lesson applies should not be applying it.

**How it is enforced.** `memory/exact_retrieval.py` builds one query over an index on the six columns. It requires the lesson to be active, the stored evidence to belong to Helo with the expected source and outcome, and the evidence payload's SHA-256 to match. It asks for at most two rows; anything other than exactly one valid row returns nothing. The query is read-only (`mode=ro` and `query_only`).

**Covered by.** An exact hit and a miss after suspension are checked in `tests/test_lean_workflow.py`. Ambiguity and a hash mismatch are not.

## 2. A lesson cannot be written without authenticated evidence

**Decision.** `record_lesson` needs two receipts, a failure and a correction, from two different operations. Each must authenticate, describe a completed operation, and carry the expected identity.

**Why.** A lesson without evidence is an assertion. The receipts are the only thing tying a lesson to something that happened, so a forged or unrelated receipt must not be accepted.

**What it does not do.** Authentication proves who produced a receipt, not that the described correction was true. That is why production activation stays disabled; see [evidence and limitations](EVIDENCE_AND_LIMITATIONS.md).

**How it is enforced.** `memory/receipt_auth.py` verifies HMAC-SHA256 or Ed25519 over canonical JSON. `memory/lean_workflow.py` checks the operation fields and identity, then stores the receipts' combined payload with its hash and writes the lesson, its index row and the evidence in one transaction.

**Covered by.** Tampered receipts, foreign identity, duplicates and the happy path are checked. Several of the other rejections are not; see the threat model.

## 3. Learning is reversible in effect

**Decision.** Lessons are never deleted by the code. A lesson that proves wrong is suspended, after which retrieval stops returning it. The evidence and the application log stay.

**Why.** Deleting a lesson destroys the record of why it was believed. Suspension stops its effect and keeps the audit trail. "Reversible" here means a wrong lesson stops being applied without erasing anything; it does not mean an automatic undo.

**How it is enforced.** `record_application` counts verified failures per lesson and sets the status to `suspended` at two. Retrieval only returns active lessons. A verified success is logged but does not change the lesson.

**What is not provided.** The repository ships no function to reactivate a suspended lesson. Reactivation would be a deliberate operator action on the database. A new lesson for the same key can be recorded after suspension, because the duplicate check counts only active lessons; it needs two new receipts.

**Covered by.** Two verified failures suspend a lesson and it is then not returned (`tests/test_lean_workflow.py`).

## 4. One agent identity per database

**Decision.** A database holds one agent's records. The identity is a single-row table, every table has a `CHECK` on the agent column, and each write checks the identity first.

**Why.** Shared memory between agents is how one agent's mistakes or poisoned data end up in another's behavior. Keeping the boundary in the schema means it holds even if a caller forgets to check.

**Covered by.** The foreign-identity receipt check. The schema constraints and `FOREIGN_DATABASE` have no automated check.

## 5. Writes never reach the default database

**Decision.** The write functions refuse to run unless the caller passes both a database path and a receipt root, and the database is not the module's default path.

**Why.** The default path is a convenient place for a test to write by accident. Refusing keeps synthetic experiments from becoming production data and makes every real write an explicit choice.

**Covered by.** A write with no database supplied is refused.

## 6. Standard library first, one optional dependency

**Decision.** The core uses only the Python standard library and SQLite. `cryptography` is needed only for Ed25519, and is imported lazily.

**Why.** A small dependency surface is easier to audit, and the HMAC path works anywhere Python does. Ed25519 matters because it separates the party that signs from the party that verifies.

**Covered by.** The lesson-cycle runner reports Ed25519 checks as skipped when `cryptography` is missing, rather than failing.

## 7. Fail closed

**Decision.** Missing keys, unknown key ids, unsupported algorithms and malformed input produce a rejected result; unsafe database paths and, on POSIX, permissive modes on a read-write open raise `RuntimeError`. There is no "best effort" mode.

**Where it falls short.** Fail-closed behavior is only as good as the code paths that handle the failure. The threat model lists cases where a rejection arrives as an exception or as raw error text rather than a code.

## 8. Honest limits over reassurance

**Decision.** The documentation says what is not covered, what is not tested, and what was found wrong. A control with no automated check is labelled as such.

**Why.** A security reader needs to know where the claims stop. Overstating a control is worse than not having it.
