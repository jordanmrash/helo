# Releasing

Releases are made from a tag on `main` by the `release.yml` workflow. There is one maintainer, so no second person reviews a release; what stands between a change and a release is the repository's settings and the automated checks, described in [SECURITY.md](../SECURITY.md) and [release checks](RELEASE_CHECKS.md).

## Making a release

1. Open a pull request that sets `version` in `pyproject.toml`, adds a `## X.Y.Z - date` section to `CHANGELOG.md`, and updates anything else that names the version. It needs the required checks and signed commits, like any other change.
2. After it is merged, tag the merge commit and push the tag: `git tag -s vX.Y.Z -m "vX.Y.Z"`, then `git push origin vX.Y.Z`. A lightweight tag also works; the workflow does not require a signed tag.
3. The `release` workflow then runs two jobs.
   - **`build`** (read-only permissions) requires that the tagged commit is on `main`, builds the sdist and the wheel, runs `twine check --strict`, and runs `scripts/check_dist.py` with `--smoke` and `--sdist-tests`. That checks the contents and metadata of both files, that the tag is `v` plus the package version, that `CHANGELOG.md` has a section for it, that the wheel installs in a clean environment and works from another directory, and that the sdist's own tests pass. It uploads the files as a workflow artifact.
   - **`publish`** (the only job with write permissions, and it builds nothing) downloads that artifact, attests its build provenance, and creates the GitHub release with the changelog section as the notes and both files attached.
4. Look at the release page and verify the files, as below.

Starting the workflow by hand (`workflow_dispatch`) runs only the `build` job, as a dry run. Nothing is attested or released.

## Verifying a release

```sh
gh release download vX.Y.Z --repo jordanmrash/helo
gh attestation verify helo_memory_reference-X.Y.Z-py3-none-any.whl --repo jordanmrash/helo
gh attestation verify helo_memory_reference-X.Y.Z.tar.gz --repo jordanmrash/helo
```

A successful verification shows that GitHub's attestation service recorded each file, by its SHA-256 digest, as built by this repository's `release.yml` workflow at a particular commit. It does not show that the code at that commit is correct or safe, and it only helps someone who runs the command.

## What is not done

- **Nothing is published to PyPI.** When this was checked on 2026-12-12, `helo-memory-reference` and `helo-memory` returned 404 on PyPI's public JSON API and `helo` was taken by an unrelated project. Not being found is not a reservation, so check again before relying on it. Publishing would need a PyPI account with two-factor authentication, a trusted-publisher entry for this repository and `release.yml`, a publish job with `id-token: write`, and a dry run on TestPyPI first. None of that exists yet.
- **The attestation and release steps have run once.** The first real run was the `v0.4.0` tag on 2026-12-13: the `build` and `publish` jobs both succeeded, `gh attestation verify` succeeded for the wheel and for the source distribution, and a copy of the wheel with one bit changed was refused. That is one run, started by the maintainer, on one tag. The `build` job's checks also run on every pull request through `package.yml`. Releases up to v0.3.0 were created by hand and carry no files and no provenance.
- **Build tools are not pinned.** `build`, `twine`, `trove-classifiers` and setuptools are installed at their latest versions. The attestation records the workflow run, not those versions.
- **Builds are not checked for reproducibility.** Two builds of the same commit are not compared.
- **There is no software bill of materials.**
- **An attestation is only as trustworthy as the workflow and the account behind it.** Anyone who controls the maintainer's account can tag and attest anything, which is why the repository's settings matter more than this workflow.
