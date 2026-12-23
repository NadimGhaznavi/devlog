# UC-DL · Track project work through DevLog

[Project scenarios](../README.md) · [bmforge-dl](../../../.agents/skills/bmforge-dl/references/specification.md) `0.4.0` · [Pin](../../../.agents/bmforge/lock.json)

DevLog uses its own installed client to track work in this checkout.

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

An explicit `dl publish` request covers the reviewed candidate commit and push. Restart tracking after the commit and verify the exact candidate before publishing. DevLog 2.1.0 cannot save a description with `dl close`. Pause the task and report its ID and intended description in that case.

## Artifacts

The [project instructions](../../../AGENTS.md) enable automatic tracking.
The [release script](../../../scripts/new-release.sh) retains its existing approval checks.
Verify pins with `python3 .agents/bmforge/manage.py verify --project .`.

## Acceptance

The installed client 1.0.0 confirmed task 812 in `nadimghaznavi/devlog`
before skill installation. The following checks remain separate.

In a disposable project, verify tracking precedes discussion, read-only
review, skill installation and resumed edits. Fail the start and verify
the agent stops before work begins. Check a commit
and push, a local merge and a release separately. Include an unrelated
edit and verify it stays out of history. Interrupt recording and confirm
that recovery produces no duplicate commit or release.
