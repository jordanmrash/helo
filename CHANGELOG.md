# Changelog

## 0.4.0 - 2026-12-13

This release changes how the project is tested, packaged, documented and released. The four library modules in `memory/`, which are the only code in the wheel, are byte-for-byte identical to 0.3.0. The one change to runtime code in the repository is in the optional front door (see Fixed).

### Fixed

- Front door: a client that reuses its connection and is still sending a body over 1 MiB could lose the `413` response to a connection reset (39 of 80 attempts in a scratch measurement). The front door now answers `413` with `Connection: close`, discards the rest of the upload without buffering it, and disconnects a client that keeps sending past 2 MiB. Bodies up to 1 MiB behave as before and nothing oversized is forwarded. A deployment that runs its own copy of `frontdoor.mjs` keeps the old behavior until it is updated. (#17)
- Documentation: `SECURITY.md` said repository policy requires an approving review. It does not; the repository has one maintainer, and `SECURITY.md` now describes the actual branch protection and what that means for review. (#13)
- Documentation: several documents said an existing database with group or other permissions is refused on POSIX. That is true only when the database is opened read-write; `exact_retrieval.lookup` opens it read-only and does not check the mode. The corrected wording is in `SECURITY.md`, the architecture, evidence, design, troubleshooting and threat-model pages. The 0.2.0 entry below predates this correction. (#19)

### Changed

- `cryptography` is now constrained to `>=44,<52` (was `>=44,<47`). CI runs the newest release in that range and the oldest, 44. GitHub Actions moved to checkout v7, setup-python v7, codeql-action v4 and gitleaks-action v3. (#11, #16)
- Packaging: the licence is an SPDX expression (`MIT`), which needs `setuptools>=77` to build from source; the metadata now has an author name, keywords, classifiers for Python 3.11 to 3.13 on Windows and Linux, six project URLs and a `release` extra. The source distribution now holds the tests, scripts, docs, workflows and the licence file, and CI installs the wheel in a clean environment and runs the source distribution's own tests. (#18)
- Workflows: every action is pinned to a commit hash, each job declares its own token permissions, checkouts no longer persist credentials, jobs have timeouts, and Dependabot groups action updates. (#14)
- README: the compatibility sentence no longer says the library was "tested" with the Helo agent package. That use happened outside this repository and cannot be reproduced from it. (#19)

### Added

- Tests: the two script-style regression files are now `unittest` test cases with shared fixtures, and there are 69 unit tests in all. They need only the standard library, and pytest also collects them. The front door has 29 tests that run with Node's built-in runner. (#15, #17)
- CI: a test matrix runs the unit tests on Python 3.11, 3.12 and 3.13 on Ubuntu and Windows under branch coverage (89% on Ubuntu and 87% on Windows when it was added; the floor is 85%), plus a run with the oldest supported `cryptography` and a run with none. Coverage is measured inside the job, with no external service. The front door tests run on Node 22 and 24 on both systems. (#16, #17)
- Release gate: new rules that fail on an unpinned action, a job without its own permissions, a `pull_request_target` trigger, a page in `docs/` that the docs index does not link, and a rejection code in `memory/` that the API reference omits or lists wrongly. (#14, #19)
- Packaging checks and a release workflow: `scripts/check_dist.py` checks the built wheel and source distribution, installs the wheel in a clean environment and runs the source distribution's tests; a package workflow does this on Ubuntu and Windows. A release workflow, run when a `v*` tag is pushed, builds the files, checks them, attests their build provenance and creates the GitHub release from this changelog. See `docs/RELEASING.md` for how to verify a release. (#18)
- Community files: code of conduct, support guide, bug and feature issue forms, a private contact request form, a pull request template, CODEOWNERS, `.gitattributes` and `.editorconfig`. (#12, #13)
- Documentation: a threat model, a design-decisions page, an API reference rewritten from the code (every function signature, the receipt format and all 18 rejection codes), a docs index, and `docs/RELEASING.md`. (#13, #18, #19)

### Known issues

Eleven limitations found in review are documented in `docs/THREAT_MODEL.md` (L1 to L11) and are not fixed in this release. Among them: a receipt file that is valid JSON but not an object raises an exception instead of being rejected; some rejections return raw exception text instead of a code; and the read-only open used by `lookup` does not check the file mode.

### Not done

Nothing is published to PyPI.

## 0.3.0 - 2026-12-12

- Add `frontdoor/frontdoor.mjs`: optional secret-path front door for a local MCP bridge. Loopback-only listener; forwards only `/mcp/<secret>`; constant-time path check; 1 MB body cap; transparent header forwarding; secret never logged.
- Add `docs/FRONT_DOOR.md`: design, remote-reachability boundary and known logging limitation, in general terms.
- README: front door entries and a compatibility note (tested with Helo agent package 1.0.34). No changes to the memory modules.

## 0.2.0 - 2026-12-03

First tagged release of the public tree.

- MIT license; package metadata (description, readme, license, module list) in `pyproject.toml`.
- Receipt authentication: HMAC-SHA256 with key rotation, or Ed25519 against pinned public keys; tampered receipts are refused.
- `initialize()` creates the complete schema; database paths that are links, reparse points or permissive are refused.
- Windows scripts for a DPAPI-protected receipt key and NTFS ACL provisioning.
- One-command example running both regression suites; release gate and Windows/Ubuntu CI; security workflow with Bandit, Gitleaks and CodeQL.
- Public documentation: getting started, architecture, API and rejection codes, learning lifecycle, evidence and limitations, troubleshooting, roadmap and release checks.
