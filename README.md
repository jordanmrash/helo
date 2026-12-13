# Helo

[![security](https://github.com/jordanmrash/helo/actions/workflows/security.yml/badge.svg)](https://github.com/jordanmrash/helo/actions/workflows/security.yml) [![Public source and synthetic gate](https://github.com/jordanmrash/helo/actions/workflows/public-depth.yml/badge.svg)](https://github.com/jordanmrash/helo/actions/workflows/public-depth.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**An isolated memory and procedural-lessons reference implementation that makes agent learning inspectable, bounded and reversible.** This public repository contains reusable Python/SQLite components and synthetic regression tests. It is not a complete installable Microsoft 365 agent or a production memory service.

## See the learning boundary first

```sh
pip install .            # one dependency: cryptography, for Ed25519 receipts
python examples/learning-cycle/run.py
```

```text
SYNTHETIC ONLY: temporary stores and fixture receipts; no live caller.
test_duplicate_lesson_is_rejected (test_lean_workflow.LessonWorkflowTests.test_duplicate_lesson_is_rejected) ... ok
... one line per test ...
OK
```

In about a second, against temporary databases only, the runner:

1. refuses a lesson whose evidence receipt was altered after signing;
2. records a lesson backed by two authenticated receipts and finds it again by its exact six-field key;
3. refuses the same lesson twice, and refuses a receipt issued for another agent;
4. records two failed applications, suspends the lesson, and stops returning it;
5. refuses a replayed feedback operation;
6. verifies Ed25519 signatures and HMAC key rotation.

The first block needs only the Python 3.11 standard library; without `cryptography` the signature check is reported as skipped.

## Why this exists

A lesson that is easy to remember but impossible to verify can make an agent less reliable. Helo separates an exact applicability key, authenticated evidence, the stored lesson and application feedback, and it keeps its records separate from any other agent's history. Learning is reversible: two verified failures withdraw a lesson.

## What is included

- SQLite store with Helo-only identity constraints, evidence-reference triggers, and refusal of symbolic links and reparse points (on POSIX, also of permissive file modes when the database is opened read-write).
- Exact, read-only lesson retrieval over six fields; no fuzzy or semantic fallback.
- Transactional lesson recording and feedback with duplicate, foreign-identity and replay refusal.
- Receipt authentication: HMAC-SHA256 with key rotation, or Ed25519 against pinned public keys.
- Windows provisioning scripts for a DPAPI-protected key file and NTFS ACLs.
- An optional [front door](docs/FRONT_DOOR.md) (`frontdoor/frontdoor.mjs`): a loopback-only proxy that forwards only a secret path to a local MCP bridge.

## What is not included

Live agent manifests, tenant endpoints, connection settings, user data, operation logs, production databases, or any other project's memory corpus. Production lesson activation stays disabled until independently verified task outcomes exist: an authenticated receipt proves who produced it, not that the task succeeded.

## Start here

The [documentation index](docs/README.md) lists every page.

- [Getting started](docs/GETTING_STARTED.md): clean-checkout commands and prerequisites.
- [Architecture](docs/ARCHITECTURE.md): storage, retrieval, recording, feedback and trust boundaries.
- [Threat model](docs/THREAT_MODEL.md): what Helo defends against, what it does not, and the defects found in review that are not yet fixed.
- [Design decisions](docs/DESIGN_DECISIONS.md): why retrieval is exact-key only, why evidence is authenticated and why learning is reversible.
- [API and data contracts](docs/API_REFERENCE.md): every function signature, the receipt format and every rejection code, checked against the code.
- [Learning lifecycle](docs/LEARNING_LIFECYCLE.md): the synthetic scenario and state changes.
- [Evidence and limitations](docs/EVIDENCE_AND_LIMITATIONS.md): reproducible tests and production blockers.
- [Front door](docs/FRONT_DOOR.md): optional secret-path, loopback-only proxy for a local MCP bridge.
- [Troubleshooting](docs/TROUBLESHOOTING.md), [roadmap](docs/ROADMAP.md), [release checks](docs/RELEASE_CHECKS.md) and [releasing](docs/RELEASING.md).

## Repository map

`memory/helo_memory.py` defines the store and its path and permission checks. `memory/exact_retrieval.py` performs read-only exact lookup. `memory/lean_workflow.py` records lessons and feedback. `memory/receipt_auth.py` authenticates receipts. `tests/` holds the `unittest` suites (lesson workflow, receipt authentication, the release gate's workflow and documentation rules, the packaging tools, and the checks of the API reference against the code) and their shared fixtures, `examples/learning-cycle/` the one-command runner, `scripts/` the release gate, the distribution checker, the changelog extractor and the Windows provisioning scripts, and `frontdoor/` the optional front door and its Node tests.

## Validation

```sh
python scripts/release_check.py
```

The gate parses Python, checks local documentation links and selected disclosure patterns, checks the workflow hardening rules, checks that every rejection code in `memory/` is in the API reference and every page in `docs/` is in the docs index, and runs the lesson-cycle and receipt-authentication tests. CI runs it on Windows and Ubuntu; a test matrix runs all tests under branch coverage on Python 3.11, 3.12 and 3.13 on both systems, including a run with the oldest supported `cryptography` and a run with none; a separate workflow runs the tests under unittest and under pytest with Bandit, Gitleaks and CodeQL; a front-door workflow runs the Node tests for `frontdoor/` on Node 22 and 24 on both systems. A package workflow builds the source distribution and the wheel on both systems (Python 3.11 and 3.13), checks their contents and metadata, installs the wheel in a clean environment and runs the source distribution's tests; a release workflow builds the release files from a version tag and attests their build provenance ([releasing](docs/RELEASING.md)). Run every test locally with `python -m unittest discover -s tests -v`.

## Compatibility

Used with the Helo declarative agent package 1.0.34. That use happened outside this repository and cannot be reproduced from it; see [evidence and limitations](docs/EVIDENCE_AND_LIMITATIONS.md). The agent package is versioned separately from this library.

## Relationship to ACL and AoR

Helo focuses on isolated exact memory and procedural lessons. [Agent Construct Lab](https://github.com/jordanmrash/agent-construct-lab) focuses on construct and adapter evidence. [Agent of Record](https://github.com/jordanmrash/agent-of-record) is the broader operating-foundation reference. They are separate projects with separate runtimes, and Helo inherits neither their memories nor their operational status.

## Contributing and license

Use synthetic data and preserve unresolved limitations. See [contribution guidance](CONTRIBUTING.md), [security](SECURITY.md) and [change history](CHANGELOG.md). Released under the [MIT license](LICENSE).
