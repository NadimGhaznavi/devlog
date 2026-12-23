# UC-DL · Track project work through DevLog

[Project scenarios](../README.md) · [bmforge-dl](../../../.agents/skills/bmforge-dl/references/specification.md) `__SPEC_VERSION__` · [Pin](../../../.agents/bmforge/lock.json)

**Starter · unverified.** Identify the checkout, approved change and release owner.

## Use case

A maintainer asks an agent to fix a defect and later authorizes a commit
and push. The agent tracks the work without a separate reminder.

## Analysis

The maintainer controls what may be published. DevLog tracks the task.
Git owns the history and the project owns the release procedure.

## Design

Run `dl start` before every new or resumed task. Wait for success.
Check the scope of every changed file.
Use the [skill](../../../.agents/skills/bmforge-dl/SKILL.md) for the
approved operation. If recording fails after Git succeeds, preserve the
commit and identify it by its full ID.

## Artifacts

Link the project instructions, release script and verification procedure.
Record the client version and the observed task, commit or release tag.

## Acceptance

In a disposable project, verify tracking precedes discussion, read-only
review, skill installation and resumed edits. Fail the start and verify
the agent stops before work begins. Check a commit
and push, a local merge and a release separately. Include an unrelated
edit and verify it stays out of history. Interrupt recording and confirm
that recovery produces no duplicate commit or release.
