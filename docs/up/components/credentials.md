# UC-CREDENTIALS · Reuse a credential after reinstall

[Project scenarios](../README.md) · [bmforge-credentials](../../../.agents/skills/bmforge-credentials/references/specification.md) `0.2.0` · [Pin](../../../.agents/bmforge/lock.json)

DevLog uses this component for [UC-01](../UC-01.md).

## Use case

An operator provisions access for a role. Reinstallation reuses the owned credential. A wrong target must stop delivery.

[Analysis](#analysis) · [Design](#design) · [Artifacts](#artifacts) · [Acceptance](#acceptance)

## Analysis

The issuer owns authority, the provisioner verifies identity and destination, and the application consumes only its delivered credential.

## Design

Declare names and targets in the manifest. Provision through the project scripts. Keep values out of source, diagrams and evidence. An empty declaration needs no provisioning service.

For MariaDB, manage one password for both TLS-required source accounts.
Only the K3s server consumes the mounted Secret. [Configuration](../../../devlog/interface/Configuration.py)
reads it when [TaskStore](../../../devlog/interface/TaskStore.py) opens or replaces a connection.
Native clients receive no database delivery. [Cluster tests](../../../tests/test_cluster.py)
cover replacement and rejection of legacy password sources.

## Acceptance

With disposable inputs, provision twice and compare identity without exposing values. Verify refusal for a different target and retention after uninstall. Interrupt rotation between accounts and verify recovery before delivery.

See [local results and outstanding live checks](../UC-01.md#acceptance).

## Artifacts

[Declaration](../../../credentials.json), [helper](../../../scripts/credentials.py), [entry point](../../../scripts/credentials.sh) and [tests](../../../tests/test_container.py).
