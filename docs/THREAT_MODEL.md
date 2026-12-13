# Threat model

This page says what Helo's code defends against, what it does not, which controls have an automated check today, and which defects were found in review and are not yet fixed. It describes the library in `memory/` and the optional front door in `frontdoor/`. It is a reference implementation, not a hardened service; the [README](../README.md) and [evidence and limitations](EVIDENCE_AND_LIMITATIONS.md) say what is not included.

Statements about checks are about this repository at the time of writing. A control marked "no automated check" is implemented, but nothing in CI would notice if it broke.

## What is being protected

| Asset | Why it matters |
|---|---|
| The SQLite database of lessons, memories and evidence | Lessons change what an agent does. A wrong or planted lesson changes behavior. |
| Evidence receipts | They are the only thing that lets a lesson be written. |
| Receipt keys (HMAC secret, Ed25519 public keys) | The HMAC secret can forge receipts. Public keys pin who may sign. |
| The front-door secret (if the front door is used) | Whoever has the secret path can reach the local bridge behind it. |

## Trust boundaries

1. **The calling code is trusted.** It chooses the database path and the receipt root, and it can call every function. Helo does not defend against its own caller.
2. **Receipt files are not trusted until authenticated.** They are read from a caller-supplied root, parsed as JSON, and verified before any field is used.
3. **The environment is trusted to hold keys.** Keys come only from environment variables. Anything that can set them can make any receipt valid.
4. **The database file is trusted storage with guard rails.** Schema constraints and triggers stop accidental or foreign writes through the API. They do not stop someone who can open the file directly.
5. **The front door is a separate, optional boundary** between a network and a local bridge. See [the front door](FRONT_DOOR.md).

## Controls and how they are backed

| # | Threat | Control | Where | Automated check today |
|---|---|---|---|---|
| T1 | An altered or forged receipt is accepted | Receipt authentication (HMAC-SHA256 or Ed25519) over canonical JSON; fail closed | `memory/receipt_auth.py` | A tampered HMAC receipt is refused (`tests/test_lean_workflow.py`). Ed25519 verification, a tampered Ed25519 receipt, and HMAC key rotation are checked in `tests/test_security_controls.py`. No check for an unknown signing key, an unsupported algorithm, or a missing or short HMAC key. |
| T2 | A receipt from another agent identity is used as evidence | `authenticated_agent_id` and `identity_verified_by` must match (`AGENT_IDENTITY_UNVERIFIED`) | `memory/lean_workflow.py` | Yes, `tests/test_lean_workflow.py` |
| T3 | A receipt path outside the receipt root | Path must resolve under the root and end in `.json` (`FOREIGN_PATH`) | `memory/lean_workflow.py` | No automated check |
| T4 | A failed, timed-out or incomplete operation is used as evidence | Status, exit code, timeout flag and required fields are checked | `memory/lean_workflow.py` | No automated check |
| T5 | The same lesson is written twice | `DUPLICATE_LESSON` | `memory/lean_workflow.py` | Yes |
| T6 | An operation is replayed | The operation id is the primary key of the application log; one operation cannot be both the failure and the correction (`SAME_OPERATION`) | `memory/lean_workflow.py` | A replayed feedback operation is refused (`tests/test_lean_workflow.py`); it is refused with raw database error text (see limitation L2). No check for `SAME_OPERATION`. |
| T7 | Writes reach the default database | Writes are refused unless the caller supplies a database and a receipt root, and the database is not the default path (`PRODUCTION_WRITES_DISABLED`) | `memory/lean_workflow.py` | Partly: a write with no database supplied is refused |
| T8 | Another agent's records end up in the database | A single-row identity table, `CHECK (agent = 'helo')` on every table, triggers requiring an evidence reference with the `helo:` prefix, and a check before each write (`FOREIGN_DATABASE`) | `memory/helo_memory.py`, `memory/lean_workflow.py` | No automated check |
| T9 | The database path is a symbolic link or Windows reparse point | The path and its parent are rejected (`UNSAFE_DATABASE_PATH`) | `memory/helo_memory.py` | Symbolic links, wherever the test can create one; otherwise it reports a skip. Windows reparse points: no check. |
| T10 | The database file is readable by other users | On POSIX the file is created with mode 0600 and an existing group- or world-accessible file is refused when it is opened read-write (`INSECURE_DATABASE_PERMISSIONS`); a read-only open, which is what `exact_retrieval.lookup` does, does not check the mode (see L9) | `memory/helo_memory.py` | Yes, on POSIX only, for the read-write refusal. The read-only gap and Windows have no check. |
| T11 | Retrieval returns a fuzzy or ambiguous match | Lookup requires all six key fields to match exactly, at most one active lesson, and a valid evidence hash; otherwise it returns nothing | `memory/exact_retrieval.py` | An exact hit and a miss after suspension are checked. No check that ambiguity or a hash mismatch returns nothing. |
| T12 | A wrong lesson keeps being applied | Two verified failures suspend the lesson; suspended lessons are never returned | `memory/lean_workflow.py` | Yes |
| T13 | Stored evidence is changed after the fact | The evidence payload's SHA-256 is checked on every lookup | `memory/exact_retrieval.py` | No automated check. Anyone who can write the file can change the payload and its hash together. |
| T14 | SQL injection | Values are bound parameters; the one dynamically built `WHERE` clause uses column names from a fixed constant | `memory/*.py` | Review only. CI runs Bandit at high severity and high confidence only. |
| T15 | Secrets or private data are committed | The release gate scans tracked files for forbidden artifact names and selected patterns; Gitleaks runs in CI; GitHub secret scanning and push protection are enabled on the repository | `scripts/release_check.py`, CI | The gate and Gitleaks run on every push and pull request. The gate's scanner is deliberately narrow ([release checks](RELEASE_CHECKS.md)). |
| T16 | Someone reaches the local bridge through the front door | Secret path, loopback-only listener, request size limit, bounded error logging | `frontdoor/frontdoor.mjs` | Yes: `frontdoor/tests/frontdoor.test.mjs` covers the secret path and wrong paths, methods, loopback-only binding, the 1 MiB limit, bounded error logging, and that the secret is not logged. Not covered: the constant-time comparison, the upstream timeout, TLS (there is none), and how the front door is exposed. See [the front door](FRONT_DOOR.md). |
| T17 | A workflow is changed to use an unpinned action, broader token permissions or `pull_request_target` | Release-gate rule: actions pinned to commit hashes with a version comment, every job declares permissions, no `pull_request_target` (see [release checks](RELEASE_CHECKS.md)) | `scripts/release_check.py` | The rule runs on every push and pull request and passes on the current workflows. The rule's failure cases and its allowance for local actions are tested in `tests/test_release_check.py`. |
| T18 | A release file is not what the source says, or comes from somewhere else | Release files are built in CI from a tag on `main`, checked by `scripts/check_dist.py` (contents, metadata, an install in a clean environment, the source distribution's own tests) and attested with build provenance; see [releasing](RELEASING.md) | `.github/workflows/package.yml`, `.github/workflows/release.yml`, `scripts/check_dist.py` | The build and the checks run on every pull request, and the checker's failure cases are tested in `tests/test_packaging_tools.py`. The attestation and release steps ran for the first time on the `v0.4.0` tag, and both released files verified with `gh attestation verify`; that is one run so far. |
| T19 | The documentation says the code does something it does not | A gate rule requires every rejection code in `memory/` to appear in the API reference and every code listed there to exist, and every page in `docs/` to be linked from `docs/README.md`; unit tests check each function signature in the API reference index, its code table's "Named in a test" column, and that every test name quoted in the docs exists | `scripts/release_check.py`, `tests/test_api_reference.py`, `tests/test_documentation_rules.py` | Yes. These checks do not read the prose, so a wrong sentence still passes. The API reference was written by running the code, not generated from it. |

## What Helo does not defend against

- **A compromised host or runtime identity.** Whoever can run as the Helo identity can open the database, read the environment keys, and write anything.
- **A holder of the HMAC secret.** HMAC proves possession of a shared key, so anyone with it can forge receipts. Ed25519 with pinned public keys removes that, because the verifier never holds a signing key.
- **Whether the receipts are true.** A valid receipt proves who produced it, not that the reported correction happened. `verified_correction` is a label supplied by the caller's own pipeline. This is why autonomous production activation stays disabled.
- **Confidentiality of the database at rest.** Nothing is encrypted. Use disk encryption or an encrypted database, as described in [SECURITY.md](../SECURITY.md).
- **Denial of service.** There is no rate limiting. Query fields are limited to 256 characters.
- **Concurrent writers beyond SQLite's own locking.** Writes use `BEGIN IMMEDIATE`; there is no other coordination.
- **Multi-tenant use.** The schema is built around one agent identity.
- **A malicious caller.** See trust boundary 1.
- **Supply-chain compromise beyond what CI checks.** GitHub Actions are pinned to full commit hashes with the version in a comment, and the release gate fails if one is not. A pinned hash stops a moved tag; it does not stop a compromised release that was pinned on purpose. The Python dependency (`cryptography`) is held to a version range, not to hashes. A dependency review runs on pull requests but looks only at changes to declared dependencies (see [release checks](RELEASE_CHECKS.md)). Build provenance is attested for v0.4.0, one release so far; releases up to v0.3.0 were made by hand and carry no files and no provenance. Build tool versions are not pinned.

## Known limitations found in review, not yet fixed

Each was reproduced against the code on `main`. They are listed here so a reader does not have to find them.

- **L1. A non-object receipt can raise instead of being rejected.** A receipt file that is valid JSON but not an object (for example `[]`) makes `receipt_auth.verify` raise `AttributeError`. `record_lesson` and `record_application` do not catch it, so the caller gets an exception rather than `REJECTED`.
- **L2. The `error` field is not a closed set of codes.** Some rejections return raw exception text, including SQLite constraint messages and operating-system messages that contain absolute file paths.
- **L3. The read-only open does not quote the database path.** It builds a SQLite URI from the path as given. In review, a lookup on a path containing `#` did not open the requested file: SQLite treated the `#` as the start of a URI fragment, created a new empty file named after the part before it, and failed with `no such table: lesson_index`. So for such paths the read-only guarantee does not hold, and the lookup writes a file.
- **L4. Read-back checks use `assert`.** The two read-back verifications in `memory/lean_workflow.py` are removed when Python runs with `-O`. Do not run Helo with `-O`.
- **L5. Canonical JSON accepts `NaN` and `Infinity`,** which are not valid JSON. Signer and verifier agree on the bytes, so this is not an authentication bypass, but it is nonstandard.
- **L6. Windows protections are scripts, not code.** The library does not read the DPAPI key file that `scripts/new-protected-receipt-key.ps1` creates. `scripts/protect-windows-storage.ps1` runs `icacls /verify`, which checks that an ACL is well formed rather than who can access the file. Neither script is exercised by CI.
- **L7. The default database path is next to the module file.** After `pip install` that is inside the Python installation. Writes to it are refused by design, so real use needs an explicit path.
- **L8. Dead code.** In `memory/receipt_auth.py`, the check for `RECEIPT_SIGNING_KEY_UNKNOWN` inside the `except` branch can never run, because that error is raised before the `try`.
- **L9. The POSIX permission check applies to read-write opens only.** `helo_memory.connect(path, readonly=True)`, which `exact_retrieval.lookup` uses, does not check the file mode; a lookup on a database with mode 0644 returned normally in review. The symbolic-link check applies to every open.
- **L10. Database-guard failures are exceptions, not rejected results.** `UNSAFE_DATABASE_PATH` and `INSECURE_DATABASE_PERMISSIONS` raised while `record_lesson` or `record_application` open the database propagate as `RuntimeError`, because those functions do not catch it, and `DATABASE_NOT_FOUND` from `lookup` is a `RuntimeError` too. A caller that handles only `status: REJECTED` will crash instead.
- **L11. Writing to a path that does not exist creates a file.** `record_lesson` and `record_application` open the database read-write, which creates an empty file there (mode 0600 on POSIX) and then rejects the request with SQLite's `no such table: identity` instead of a code. A database whose identity table is empty is rejected with `'NoneType' object is not subscriptable`.

## Maintainership

The repository has one maintainer and no required independent review. [SECURITY.md](../SECURITY.md) says exactly what branch protection does require and why code-review scoring tools will rate it low.

## Reporting

Follow [SECURITY.md](../SECURITY.md). Do not put vulnerability details in a public issue.
