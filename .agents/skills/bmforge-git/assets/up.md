# UC-GIT · Publish approved files

[Project scenarios](../README.md) · [bmforge-git](../../../.agents/skills/bmforge-git/references/specification.md) `__SPEC_VERSION__` · [Pin](../../../.agents/bmforge/lock.json)

**Starter · unverified.** Confirm the project goal and record the decision before treating it as approved.

## Use case

A publisher submits an authorized update. The destination receives the selected files. An unrelated edit in the publishing clone stops the operation.

[Analysis](#analysis) · [Design](#design) · [Artifacts](#artifacts) · [Acceptance](#acceptance)

## Analysis

The publisher identifies the managed files and intended revision. Publication must preserve unrelated work and distinguish local changes from remote success.

## Design

Use the managed-file operation of the project Git interface with a clean dedicated clone and an explicit allowlist. Keep repository-wide commits separate.

**Pinned references only** — [`Git.py`](../../../.agents/skills/bmforge-git/assets/Git.py)

## Acceptance

Against a disposable remote, compare the published tree with the approved set. Check rejection of an unrelated edit and a failed push.

**Evidence** — Not run. Link tests and record the revision and observed results.

## Artifacts

Link the publishing call, allowlist, Git interface and local remote tests.
