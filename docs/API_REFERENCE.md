# API and data contract reference

This page describes what the code in `memory/` does. It was written by reading the code and running each case on Linux with Python 3.12; it is not generated from the code. Automated checks stop it drifting in specific ways: the release gate fails if a rejection code in `memory/` is missing from the code table below, or listed there but gone from the code, and `tests/test_api_reference.py` checks every function signature in the index, the code table's "Named in a test" column, and that every test name quoted in the docs exists. None of them reads the prose, so a wrong sentence can still pass. Defects found while writing this page are listed in the [threat model](THREAT_MODEL.md), not here.

## Function index

| Function | What it does |
|---|---|
| `helo_memory.connect(path=DB, readonly=False)` | Opens the database, applying the path and permission checks. |
| `helo_memory.initialize(path=DB)` | Creates a new database with the full schema. |
| `helo_memory.status(path=DB)` | Returns the agent, the memory and lesson counts and the SQLite integrity result. |
| `exact_retrieval.lookup(criteria, db=None)` | Finds the one active lesson that matches six exact fields. |
| `exact_retrieval.schema_sql()` | Returns the SQL for the exact-match table and index. |
| `lean_workflow.record_lesson(d, db=None, record_root=None)` | Records a lesson backed by two authenticated receipts. |
| `lean_workflow.record_application(d, db=None, record_root=None)` | Records feedback on a lesson backed by one authenticated receipt. |
| `lean_workflow.validate_8938(ref, root, expected_agent='Helo')` | Validates one receipt file; used by the two functions above. |
| `lean_workflow.valid_request(d, keys)` | Checks the shape of a request dictionary; used by the two functions above. |
| `lean_workflow.hashfile(p)` | Returns the SHA-256 of a file. |
| `receipt_auth.canonical(receipt, excluded)` | Returns the canonical bytes that a signature covers. |
| `receipt_auth.verify(receipt)` | Authenticates a receipt or raises. |
| `receipt_auth.sign_ed25519(receipt, private_key_b64, key_id)` | Returns an Ed25519-signed copy of a receipt, for producers. |

Names that start with an underscore are internal. The module constants are `helo_memory.DB` (the default database path, a file next to the module), `helo_memory.AGENT` (`helo`) and `exact_retrieval.FIELDS` (the six retrieval fields, which `lean_workflow.FIELDS` repeats). Run as a script, `python memory/helo_memory.py` creates the default database beside the module and prints its status.

## Base store: helo_memory.py

`initialize(path)` refuses an existing path with `RuntimeError("Refusing to initialize existing memory database")`. Otherwise it creates the `identity` table (one row, with a check that the agent is `helo`), the `memories`, `lessons`, `evidence` and `lesson_index` tables, the exact-match index `idx_helo_exact`, and two triggers that abort an insert into `memories` or `lessons` whose `evidence_ref` does not start with `helo:`. The `application_log` table is not created here; the first `record_application` call creates it.

`connect(path, readonly=False)`:

- **Every open** checks the database file and its parent folder, when they exist, and raises `RuntimeError("UNSAFE_DATABASE_PATH")` if either is a symbolic link or, on Windows, a reparse point. Other ancestors are not checked.
- **Read-only** (`readonly=True`, which `exact_retrieval.lookup` uses) raises `RuntimeError("DATABASE_NOT_FOUND")` if the file does not exist, then opens it with the SQLite URI `mode=ro` and `PRAGMA query_only=ON`. It does not check the file mode. The timeout is 3 seconds.
- **Read-write** creates the file if it is missing, and on POSIX sets a new file to mode 0600. An existing file that group or others can access is refused with `RuntimeError("INSECURE_DATABASE_PERMISSIONS")`. Nothing is checked on Windows, where a deployment needs NTFS ACLs ([security](../SECURITY.md)). The timeout is 5 seconds.
- Foreign keys are switched on for every connection.

`status(path)` returns `{"agent", "memories", "lessons", "integrity"}`; `integrity` is `ok` for a healthy file.

## Retrieval: exact_retrieval.lookup

The criteria dictionary must contain exactly `agent_id`, `scope`, `problem_signature`, `compatibility_contract`, `applicability` and `exceptions`. Anything else raises `ValueError("invalid query fields")`. `agent_id` must be `Helo` and every value a string of 1 to 256 characters; otherwise `ValueError("invalid Helo query")`.

The database is opened read-only, so the connection errors above apply (`DATABASE_NOT_FOUND`, `UNSAFE_DATABASE_PATH`). The query joins the exact-match index to the lessons whose agent is `helo` and whose status is `active`, and to their evidence (agent `helo`, source `helo_runtime`, outcome `verified_correction`), reads at most two rows, and keeps a row only if the SHA-256 of the stored payload equals the stored hash. It returns `{"lesson_id", "content", "evidence_ref"}` only when exactly one row matched and it is valid; no match, more than one match, or a hash mismatch all return `None`.

`schema_sql()` returns a tuple of two SQL strings: the `lesson_index` table and the `idx_helo_exact` index, both `IF NOT EXISTS`.

## Recording: lean_workflow.record_lesson

The request `d` is a dictionary with exactly the six retrieval fields plus `lesson_text`, `failure_record` and `correction_record`. `agent_id` must be `Helo`, and every value, including `lesson_text`, must be a string of 1 to 256 characters. `failure_record` and `correction_record` are paths to receipt files.

`db` and `record_root` must both be given, and `db` must not resolve to the default database path. The checks run in this order, and the first failure is returned:

1. request shape (`INVALID_INPUT`), then `db` and `record_root` (`PRODUCTION_WRITES_DISABLED`);
2. each receipt, failure first, as described below;
3. the two receipts' `op_id` values must differ (`SAME_OPERATION`);
4. inside one `BEGIN IMMEDIATE` transaction: the database's identity row must say `helo` (`FOREIGN_DATABASE`), and no active lesson may already have the same six fields (`DUPLICATE_LESSON`);
5. the evidence, the lesson and its index row are inserted, the lesson is read back, and the transaction commits.

The evidence id is `helo:` plus the SHA-256 of the two receipts' operation ids and file hashes, so the same pair of receipts cannot back two lessons: the second write is rejected with SQLite's `UNIQUE constraint failed: evidence.id`. The duplicate check counts only active lessons, so after a lesson is suspended a new lesson for the same key can be recorded with two new receipts.

Success returns `{"status": "COMPLETED", "lesson_id": <int>, "readback_verified": True}`. Rejections return `{"status": "REJECTED", "error": <code>}`; see the code table for which failures are returned this way and which raise.

### What a receipt must contain

`validate_8938` checks one receipt file, in this order:

1. The path must resolve under `record_root` and end in `.json`, in any letter case (`FOREIGN_PATH`). A path that does not exist cannot be resolved, and is rejected with the operating system's own message instead.
2. The file must parse as a JSON object. Text that is not JSON is rejected with the parser's message. A JSON value that is not an object (for example `[]`) raises `AttributeError`.
3. `receipt_auth.verify` must accept it (the authentication codes below).
4. `tool` must be `run_job` or `run_batch_file`, `status` must be `COMPLETED`, `exit_code` must be `0` and `timed_out` must be `false` (`INVALID_8938_OPERATION`).
5. `op_id`, `script` and `sha256_run` must be present and non-empty (`INCOMPLETE_8938_OPERATION`). Only presence is checked; `sha256_run` is not validated as a digest.
6. `authenticated_agent_id` must equal the expected agent, `Helo`, and `identity_verified_by` must hold the value shown below (`AGENT_IDENTITY_UNVERIFIED`).

It returns `{"op_id", "record_sha256"}`, where `record_sha256` is the SHA-256 of the file's bytes. A minimal receipt for the HMAC algorithm looks like this (the signature is computed as described under receipt authentication):

```json
{
  "tool": "run_job",
  "status": "COMPLETED",
  "exit_code": 0,
  "timed_out": false,
  "op_id": "example-operation-1",
  "script": "approved.ps1",
  "sha256_run": "any non-empty value",
  "authenticated_agent_id": "Helo",
  "identity_verified_by": "8938",
  "receipt_hmac_sha256": "the HMAC-SHA256 hex digest"
}
```

## Feedback: lean_workflow.record_application

The request is a dictionary with exactly `agent_id`, `lesson_id`, `operation_id`, `outcome` and `evidence_ref`. All values are strings of 1 to 256 characters, `agent_id` must be `Helo`, and `outcome` must be `verified_success` or `verified_failure` (otherwise `INVALID_INPUT`). `evidence_ref` is the path of a receipt under `record_root`. `lesson_id` must be a string that holds an integer; anything else is rejected with Python's `invalid literal for int()` message. `db` and `record_root` are required as for recording.

The receipt is validated as above, and its `op_id` must equal `operation_id` (`OPERATION_MISMATCH`). The lesson must exist with agent `helo` (`LESSON_NOT_FOUND`). Inside one transaction the operation is inserted into `application_log`, whose primary key is the operation id, so a repeated operation id is rejected with SQLite's `UNIQUE constraint failed: application_log.operation_id`. A `verified_failure` adds one to the lesson's failure count, and once the count reaches two the status becomes `suspended`. A `verified_success` changes nothing. Feedback continues to be accepted for a suspended lesson, and its status does not return to `active`.

Success returns `{"status": "COMPLETED", "lesson_status": "active" or "suspended", "failures": <int>}`.

## Receipt authentication: receipt_auth.py

`canonical(receipt, excluded)` returns the receipt without the keys in `excluded`, serialized as JSON with sorted keys, the separators `,` and `:`, and UTF-8 encoding. `verify(receipt)` reads `signature_algorithm` (default `hmac-sha256`) and `signing_key_id` (default `legacy`) and then:

| `signature_algorithm` | Key source | Signature field | Failure |
|---|---|---|---|
| `hmac-sha256` (default) | `HELO_RECEIPT_HMAC_KEYS_JSON` (`{"key_id": "hex"}`, rotation by `signing_key_id`); if that is unset, `HELO_RECEIPT_HMAC_KEY_HEX`, as key id `legacy` | `receipt_hmac_sha256` | an unknown key id or a key shorter than 32 bytes (256 bits) is `RECEIPT_AUTH_KEY_REQUIRED`; a wrong digest is `RECEIPT_AUTHENTICATION_FAILED` |
| `ed25519` | `HELO_RECEIPT_ED25519_PUBLIC_KEYS_JSON` (`{"key_id": "base64 of the 32-byte raw public key"}`) | `receipt_signature` (base64) | a key id that is not listed is `RECEIPT_SIGNING_KEY_UNKNOWN`; any failure to decode or verify is `RECEIPT_AUTHENTICATION_FAILED` |
| anything else | none | none | `RECEIPT_SIGNATURE_ALGORITHM_UNSUPPORTED` |

If `HELO_RECEIPT_HMAC_KEYS_JSON` is set, `HELO_RECEIPT_HMAC_KEY_HEX` is ignored. The HMAC comparison is constant-time. Ed25519 needs the `cryptography` package, which is imported when it is first needed. A malformed key variable raises the parser's own exception (`json.JSONDecodeError`, or `ValueError` for non-hex text), not a code; through `record_lesson` and `record_application` that text comes back in `error`.

`sign_ed25519(receipt, private_key_b64, key_id)` returns a copy with `signature_algorithm`, `signing_key_id` and `receipt_signature` set; `private_key_b64` is the base64 of the 32-byte raw signing key, the secret half of the pair. It is for producers: Helo never needs it.

Authentication establishes that a key holder produced the receipt. It does not establish that the business outcome the receipt reports actually occurred.

## Rejection codes

Every code in `memory/` is listed here. "REJECTED result" means `record_lesson` or `record_application` returns `{"status": "REJECTED", "error": <code>}`; for the receipt codes `receipt_auth.verify` raises `ValueError(<code>)` when called directly. "RuntimeError" means the exception propagates out of the workflow functions instead of becoming a result.

| Code | Surfaces as | Raised in | Meaning | Named in a test |
|---|---|---|---|---|
| `INVALID_INPUT` | REJECTED result | `record_lesson`, `record_application` | The request is not a dictionary with exactly the required keys, `agent_id` is not `Helo`, a value is not a string of 1 to 256 characters, or (feedback) `outcome` is not one of the two allowed values. | no |
| `PRODUCTION_WRITES_DISABLED` | REJECTED result | `record_lesson`, `record_application` | `db` or `record_root` was not given, or `db` is the default database path. | yes |
| `FOREIGN_PATH` | REJECTED result | `validate_8938` | The receipt path is outside `record_root` or does not end in `.json`. | no |
| `RECEIPT_SIGNATURE_ALGORITHM_UNSUPPORTED` | REJECTED result | `verify` | `signature_algorithm` is neither `hmac-sha256` nor `ed25519`. | no |
| `RECEIPT_AUTH_KEY_REQUIRED` | REJECTED result | `verify` | HMAC only: the key id is not configured, or its key is shorter than 256 bits. | no |
| `RECEIPT_SIGNING_KEY_UNKNOWN` | REJECTED result | `verify` | Ed25519 only: `signing_key_id` is not among the pinned public keys. | no |
| `RECEIPT_AUTHENTICATION_FAILED` | REJECTED result | `verify` | The HMAC digest does not match, or an Ed25519 key or signature could not be decoded or verified. | yes |
| `INVALID_8938_OPERATION` | REJECTED result | `validate_8938` | The receipt does not describe a completed, zero-exit, not-timed-out `run_job` or `run_batch_file` operation. | no |
| `INCOMPLETE_8938_OPERATION` | REJECTED result | `validate_8938` | `op_id`, `script` or `sha256_run` is missing or empty. | no |
| `AGENT_IDENTITY_UNVERIFIED` | REJECTED result | `validate_8938` | `authenticated_agent_id` is not `Helo`, or `identity_verified_by` does not hold the required value. | yes |
| `SAME_OPERATION` | REJECTED result | `record_lesson` | The failure and correction receipts have the same `op_id`. | no |
| `FOREIGN_DATABASE` | REJECTED result | `record_lesson` | The database's identity row names an agent other than `helo`. | no |
| `DUPLICATE_LESSON` | REJECTED result | `record_lesson` | An active lesson already has the same six fields. | yes |
| `OPERATION_MISMATCH` | REJECTED result | `record_application` | The receipt's `op_id` differs from `operation_id`. | no |
| `LESSON_NOT_FOUND` | REJECTED result | `record_application` | No lesson with that id belongs to `helo`. | no |
| `UNSAFE_DATABASE_PATH` | RuntimeError | `helo_memory.connect` | The database or its parent folder is a symbolic link or Windows reparse point. | yes |
| `INSECURE_DATABASE_PERMISSIONS` | RuntimeError | `helo_memory.connect` | POSIX, read-write open: the existing file is accessible to group or others. | yes |
| `DATABASE_NOT_FOUND` | RuntimeError | `helo_memory.connect` | Read-only open (as used by `lookup`): the file does not exist. | no |

## Rejections that are not codes

Some failures do not carry a code. They are known limitations, listed in the [threat model](THREAT_MODEL.md); do not match on their text.

- `lookup` raises `ValueError` with the messages `invalid query fields` or `invalid Helo query`. `initialize` raises `RuntimeError` with `Refusing to initialize existing memory database`.
- In a REJECTED result, `error` can hold the text of the underlying exception instead of a code: a receipt file that does not exist (the operating system's message, including the path), a receipt that is not valid JSON, a `lesson_id` that is not an integer, a repeated `operation_id` or a reused pair of receipts (SQLite's `UNIQUE constraint failed` messages), a malformed key variable, a database whose identity table is empty (`'NoneType' object is not subscriptable`), and a database that was not created with `initialize`. Recording to a path that does not exist creates an empty file there and is then rejected with `no such table: identity`.
- Some exceptions are not caught at all: a receipt that is valid JSON but not an object raises `AttributeError` out of `record_lesson`, `record_application` and `verify`, and the three `RuntimeError` codes above propagate out of the workflow functions rather than being returned.
