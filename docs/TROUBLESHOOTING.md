# Troubleshooting

## ModuleNotFoundError: helo_memory, receipt_auth

Use `python examples/learning-cycle/run.py`. The runner supplies the memory module path without changing the shell environment. To run the tests directly, use `python -m unittest discover -s tests -v` from the repository root; no `PYTHONPATH` setting is needed (see [getting started](GETTING_STARTED.md)).

## ModuleNotFoundError: cryptography

Run `pip install .`. Only the Ed25519 suite needs it; the example reports that suite as skipped instead of failing.

## RECEIPT_AUTH_KEY_REQUIRED

No HMAC key is configured, or it is shorter than 256 bits, or the receipt's `signing_key_id` is not in the key set. Set `HELO_RECEIPT_HMAC_KEYS_JSON` (or the legacy `HELO_RECEIPT_HMAC_KEY_HEX`). Do not disable verification to get a write through.

## RECEIPT_AUTHENTICATION_FAILED

The receipt changed after it was signed, or was signed with a different key. Canonical JSON excludes only the signature field; any other field change invalidates it.

## UNSAFE_DATABASE_PATH or INSECURE_DATABASE_PERMISSIONS

Both are raised as `RuntimeError`; the workflow functions do not turn them into a rejected result. `UNSAFE_DATABASE_PATH`: the database or its folder is a symbolic link or a Windows reparse point, checked on every open. `INSECURE_DATABASE_PERMISSIONS`: on POSIX, an existing database that group or others can access was opened read-write (a read-only open does not check the mode). Use a real path and mode 0600.

## DATABASE_NOT_FOUND

`exact_retrieval.lookup` opens the database read-only and raises `RuntimeError` if the path does not exist. Create it first with `helo_memory.initialize(path)`. Recording to a path that does not exist behaves differently: see the next entry.

## Rejected with SQLite, JSON or operating-system text instead of a code

Some failures reach `error` as the text of the underlying exception: a receipt file that is missing or is not valid JSON, a `lesson_id` that is not an integer, a repeated `operation_id`, or a database that was not created with `initialize` (recording to a path that does not exist creates an empty file and is rejected with `no such table: identity`). The [API reference](API_REFERENCE.md#rejections-that-are-not-codes) lists them. They are known limitations, not codes to match on.

## Existing database initialization refused

The initializer deliberately refuses an existing database. Use a new temporary location. Do not delete an operational database to force initialization.

## Lookup returns None

Check all six exact fields, active status, matching evidence labels and payload-hash consistency. No match, several matches or a hash mismatch yield None. Do not loosen exact matching merely to obtain a result.

## Lesson disappears after feedback

Two verified failures suspend it, and active retrieval excludes suspended lessons. That is the intended lifecycle.

## Test says production remains blank

The assertion concerns a redirected temporary base store. It does not query or certify an actual production database. See [limitations](EVIDENCE_AND_LIMITATIONS.md).
