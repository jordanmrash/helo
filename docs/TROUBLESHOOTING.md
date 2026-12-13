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

The database or its folder is a link or reparse point, or on POSIX is readable by group or others. Use a real path and mode 0600.

## Existing database initialization refused

The initializer deliberately refuses an existing database. Use a new temporary location. Do not delete an operational database to force initialization.

## Lookup returns None

Check all six exact fields, active status, matching evidence labels and payload-hash consistency. No match, several matches or a hash mismatch yield None. Do not loosen exact matching merely to obtain a result.

## Lesson disappears after feedback

Two verified failures suspend it, and active retrieval excludes suspended lessons. That is the intended lifecycle.

## Test says production remains blank

The assertion concerns a redirected temporary base store. It does not query or certify an actual production database. See [limitations](EVIDENCE_AND_LIMITATIONS.md).
