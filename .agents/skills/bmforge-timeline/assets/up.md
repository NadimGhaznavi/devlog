# UC-TIMELINE · Reschedule a dated item

[Project scenarios](../README.md) · [bmforge-timeline](../../../.agents/skills/bmforge-timeline/references/specification.md) `__SPEC_VERSION__` · [Pin](../../../.agents/bmforge/lock.json)

**Starter · unverified.** Confirm the project goal and record the decision before treating it as approved.

## Use case

An editor moves an item and sees the acknowledged time. A rejected move leaves the last accepted value visible.

[Analysis](#analysis) · [Design](#design) · [Artifacts](#artifacts) · [Acceptance](#acceptance)

## Analysis

The editor proposes an interval. The application enforces the editing rules and owns the accepted schedule.

## Design

Use vis-timeline through the existing HTTP service. Settle the edit callback once, after the server decision. Reconcile an uncertain outcome.

## Acceptance

Move an editable item and reload. Repeat with a forbidden change and verify the stored value did not move.

**Evidence** — Not run. Link tests and record the revision and observed results.

## Artifacts

Link the edit callback, route, validation, persistence and UI checks.
