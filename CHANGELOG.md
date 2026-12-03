# Changelog

## 0.2.0 - 2026-12-03

First tagged release of the public tree.

- MIT license; package metadata (description, readme, license, module list) in `pyproject.toml`.
- Receipt authentication: HMAC-SHA256 with key rotation, or Ed25519 against pinned public keys; tampered receipts are refused.
- `initialize()` creates the complete schema; database paths that are links, reparse points or permissive are refused.
- Windows scripts for a DPAPI-protected receipt key and NTFS ACL provisioning.
- One-command example running both regression suites; release gate and Windows/Ubuntu CI; security workflow with Bandit, Gitleaks and CodeQL.
- Public documentation: getting started, architecture, API and rejection codes, learning lifecycle, evidence and limitations, troubleshooting, roadmap and release checks.
