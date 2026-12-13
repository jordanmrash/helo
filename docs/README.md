# Documentation index

Every page in this folder is listed here. The release gate fails if a page is added without a link from this index, so nothing is orphaned. For what the project is and what it is not, start with the [README](../README.md).

## Start

| Page | What it is for |
|---|---|
| [Getting started](GETTING_STARTED.md) | Clean-checkout commands, running the tests, and measuring coverage. |

## Understand

| Page | What it is for |
|---|---|
| [Architecture](ARCHITECTURE.md) | Storage, retrieval, recording, feedback and the trust boundaries between them. |
| [Design decisions](DESIGN_DECISIONS.md) | Why retrieval is exact-key only, why evidence is authenticated, and why learning is reversible. |
| [Learning lifecycle](LEARNING_LIFECYCLE.md) | The synthetic scenario, with the test behind each step. |

## Reference

| Page | What it is for |
|---|---|
| [API reference](API_REFERENCE.md) | Every function signature, the receipt format and every rejection code, checked against the code. |
| [Front door](FRONT_DOOR.md) | The optional secret-path, loopback-only proxy, with what its tests cover and do not cover. |

## Trust

| Page | What it is for |
|---|---|
| [Threat model](THREAT_MODEL.md) | What Helo defends against, what it does not, which controls have an automated check, and the known defects. |
| [Evidence and limitations](EVIDENCE_AND_LIMITATIONS.md) | What can be reproduced from this repository and what cannot. |
| [Security policy](../SECURITY.md) | Reporting a problem, storage protection, and who maintains the project. |

## Operate

| Page | What it is for |
|---|---|
| [Troubleshooting](TROUBLESHOOTING.md) | Errors and rejections you are likely to meet, and what they mean. |
| [Release checks](RELEASE_CHECKS.md) | What the release gate and the CI workflows check and what they do not. |
| [Releasing](RELEASING.md) | How a release is built and attested, how to verify one, and what is not done. |

## Plan

| Page | What it is for |
|---|---|
| [Roadmap](ROADMAP.md) | What has been done, and proposed work that is not shipped capability. |

The files in the repository root are the [README](../README.md), [CONTRIBUTING](../CONTRIBUTING.md), [CODE_OF_CONDUCT](../CODE_OF_CONDUCT.md), [SUPPORT](../SUPPORT.md) and [CHANGELOG](../CHANGELOG.md).
