# API and data contract reference

## Base store: helo_memory.py

`initialize(path)` creates a new database with the `identity`, `memories`, `lessons`, `evidence` and `lesson_index` tables, the exact-match index and the evidence-reference triggers, and refuses an existing path. `connect(path, readonly=False)` refuses symbolic links and Windows reparse points for the file and its parent; read-only connections use `mode=ro` and `PRAGMA query_only=ON`; on POSIX a new file is set to mode 0600 and an existing group- or world-readable file is refused. `status(path)` returns agent, memory count, lesson count and SQLite integrity. The module-level `DB` path defaults beside the module; tests redirect it.

## Retrieval: exact_retrieval.lookup(criteria, db=None)

The criteria dictionary must contain exactly `agent_id`, `scope`, `problem_signature`, `compatibility_contract`, `applicability` and `exceptions`. Each value must be a nonempty string of at most 256 characters; `agent_id` must be `Helo`.

Lookup returns `lesson_id`, `content` and `evidence_ref`, or `None` when there is no unique valid match. Invalid query shape raises ValueError. The connection is read-only. Active lesson status, evidence labels and payload-hash consistency are required. `schema_sql()` returns the exact-index table and index definitions.

## Recording: lean_workflow.record_lesson(d, db=None, record_root=None)

The request contains the six retrieval fields plus `lesson_text`, `failure_record` and `correction_record`, with the same string bounds. An explicit non-default database and record root are required. Each receipt path must resolve under the root, be JSON, pass `receipt_auth.verify`, and describe a completed zero-exit operation attributed to Helo. The two operation identifiers must differ.

Success returns `status: COMPLETED`, `lesson_id` and `readback_verified`. Rejections return `status: REJECTED` and an error code, including `INVALID_INPUT`, `PRODUCTION_WRITES_DISABLED`, `FOREIGN_PATH`, `RECEIPT_AUTH_KEY_REQUIRED`, `RECEIPT_AUTHENTICATION_FAILED`, `RECEIPT_SIGNING_KEY_UNKNOWN`, `INVALID_8938_OPERATION`, `AGENT_IDENTITY_UNVERIFIED`, `SAME_OPERATION`, `FOREIGN_DATABASE` and `DUPLICATE_LESSON`.

## Feedback: lean_workflow.record_application(d, db=None, record_root=None)

Required fields are `agent_id`, `lesson_id`, `operation_id`, `outcome` and `evidence_ref`. Outcome must be `verified_success` or `verified_failure`. The receipt is authenticated as above and its operation identifier must match the request. Success returns lesson status and failure count. A repeated operation identifier is refused; two failures suspend the lesson.

## Receipt authentication: receipt_auth.py

`verify(receipt)` authenticates a receipt over canonical JSON (sorted keys, compact separators, UTF-8) with the signature field omitted.

| `signature_algorithm` | Key source | Signature field |
|---|---|---|
| `hmac-sha256` (default) | `HELO_RECEIPT_HMAC_KEYS_JSON` (`{"key_id": "hex"}`, rotation by `signing_key_id`) or `HELO_RECEIPT_HMAC_KEY_HEX` (`legacy`) | `receipt_hmac_sha256` |
| `ed25519` | `HELO_RECEIPT_ED25519_PUBLIC_KEYS_JSON` (`{"key_id": "base64"}`) | `receipt_signature` |

Keys shorter than 256 bits, unknown key ids and unsupported algorithms fail closed. `sign_ed25519(receipt, private_key_b64, key_id)` produces a signed copy for producers; Helo itself never needs the private key.

Authentication establishes that a key holder produced the receipt. It does not establish that the business outcome the receipt reports actually occurred.
