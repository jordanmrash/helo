# Security

Never commit real tenant configuration, identities, credentials, tokens, user conversations, execution records, or persistent memory databases.

The example code is for synthetic testing. A caller-provided agent name or operation status does not establish authenticated provenance.

## Reporting a security problem

Report a vulnerability privately with GitHub's private vulnerability reporting: open the repository's **Security** tab and choose **Report a vulnerability** ([direct link](https://github.com/jordanmrash/helo/security/advisories/new)). It is a repository setting, switched on in December 2026; nothing in the code enforces it. Whichever way you report:

- Do **not** put the details of a vulnerability, a proof of concept, credentials, keys, tokens, real receipts or database files in a public issue.
- If you cannot use private vulnerability reporting, open an issue with the **Private contact request** form. It asks for no details, only that you confirm none are included. The maintainer will reply in that issue to arrange a private way to share them.
- This is a one-person project with no response-time commitment. Security fixes are made on `main` and released as a new version; older versions are not patched.

If the setting is ever switched off, this section will be updated; until then the form above is the fallback.

## Receipt authentication

Evidence receipts must include `receipt_hmac_sha256`, computed over canonical JSON with that field omitted, UTF-8 encoding, sorted keys, and compact separators. The verifier reads a minimum 256-bit key from `HELO_RECEIPT_HMAC_KEY_HEX`. Keep this key outside the evidence directory and repository, protect it with the runtime identity's operating-system secret store or a managed service such as Azure Key Vault, and rotate it through a controlled deployment. Missing, invalid, or mismatched authentication fails closed.

HMAC proves possession of the shared key, not independent non-repudiation. Deployments requiring separation between signer and verifier should replace HMAC with an Ed25519 signature verified against a pinned public key and retain receipt hashes in append-only audit storage.

## SQLite storage protection

The database opener rejects symbolic links and Windows reparse points for both the database and its parent directory. Read-only consumers use SQLite URI mode=ro plus PRAGMA query_only=ON. On POSIX, new databases are restricted to mode 0600, and an existing database with group or other permissions is refused when it is opened read-write; a read-only open does not check the mode.

Windows deployments must additionally restrict the database directory and file to the dedicated Helo service identity and administrators with NTFS ACLs, verify the effective ACL during provisioning, and use BitLocker for volume encryption. Python chmod is not a complete Windows authorization boundary. Use SQLCipher or a managed encrypted database when application-layer encryption is required.

## Implemented deployment controls

Receipts support Ed25519 signatures with pinned public keys in HELO_RECEIPT_ED25519_PUBLIC_KEYS_JSON. Helo never needs the private signing key. HMAC deployments support rotation through HELO_RECEIPT_HMAC_KEYS_JSON and signing_key_id. scripts/new-protected-receipt-key.ps1 creates a machine-scoped DPAPI-protected key file with restricted ACLs; the library does not read that file, so a deployment must load the key into the environment variables named above. scripts/protect-windows-storage.ps1 sets NTFS ACLs for a dedicated service identity and then runs `icacls /verify`, which checks that the ACL is well formed; it does not report effective access, so confirm that separately. Neither script is exercised by the repository's CI. GitHub Actions run regression, Bandit, Gitleaks, generated-artifact rejection, and CodeQL. Workflows deny token permissions by default and each job asks only for what it needs; actions are pinned to commit hashes. The release gate checks both. What the branch protection on `main` does and does not require is described under [Maintainership and review](#maintainership-and-review).

## Maintainership and review

This is a one-person project. Changes reach `main` through pull requests, but there is no independent human reviewer. Read from the repository's branch protection settings in December 2026, `main` requires:

- pull requests (no direct pushes), including for administrators;
- the `test` and `analyze` status checks to pass, on a branch that is up to date with `main`;
- resolved review conversations;
- signed commits (verified signatures);
- linear history;
- no force pushes and no branch deletion.

It does **not** require an approving review. The required number of approving reviews is 0, because GitHub does not let an author approve their own pull request and there is no second maintainer. Tools that score code review, for example the OpenSSF Scorecard Code-Review check, will therefore rate this repository low on that point. That is a real limitation and the repository does not work around it. The compensating controls are automated and signed rather than independent: required CI, verified signatures, and a public history of every change. They are repository settings that the owner can change, not something the code enforces.

## History

The ten oldest commits (2026-10-26 to 2026-11-18) are shown by GitHub as not verified: seven are unsigned and three are signed with a key GitHub does not associate with the account that owns this repository. History is not rewritten, so they remain. Every commit since 2026-12-03 is verified.

## Known limitations and the threat model

[docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) lists what Helo defends against, what it does not, which controls have an automated check today, and the defects found in review that are not yet fixed. [docs/DESIGN_DECISIONS.md](docs/DESIGN_DECISIONS.md) explains why retrieval is exact-key only and why learning is reversible.
