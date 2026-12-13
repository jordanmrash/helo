# Architecture and trust boundaries

## Storage

One SQLite file per agent. The initializer creates identity, memories, lessons, evidence and an exact lesson index. Check constraints pin every row to Helo, and insert triggers refuse memories or lessons whose evidence reference is not Helo-issued. The opener refuses symbolic links and reparse points for the database and its parent folder, and opens readers in read-only query mode. On POSIX it creates new files with mode 0600 and refuses an existing group- or world-accessible file when it is opened read-write; a read-only open does not check the mode. These are storage constraints; on Windows they need NTFS ACLs and volume encryption alongside them (see [security](../SECURITY.md)).

## Exact retrieval

The retrieval module accepts six exact fields and opens SQLite read-only. It joins the lesson index, active lessons and evidence, filters for Helo records with the expected source and outcome labels, recomputes the evidence payload hash, and returns a lesson only when exactly one valid row matches. No fuzzy or semantic fallback is supplied.

## Receipt authentication

Every receipt is authenticated before it is used: HMAC-SHA256 with rotatable keys, or Ed25519 against pinned public keys. A receipt altered after signing, signed with an unknown key or signed with too short a key is refused. Authentication proves who produced a receipt, not that the reported task succeeded.

## Lesson recording

The workflow validates request shape, refuses its default database for writes, authenticates both receipts, then in one immediate transaction records the evidence, the lesson and its exact applicability index, checking database identity and active duplicates first and reading the lesson back before commit.

## Feedback

Feedback authenticates its receipt, checks the operation id, and inserts into an operation log keyed by that id, so a replay is refused. Each verified failure increments the failure count; at two the lesson is suspended and exact retrieval stops returning it. The outcome label is taken from the authenticated receipt, not independently evaluated.

## Host boundary

Microsoft 365 host tools, deployment manifests, live receipts and operational databases are not packaged here. A production integration still needs an independent outcome verifier. The public tests exercise reference logic only.
