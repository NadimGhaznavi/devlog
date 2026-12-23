# UC-INSTALLATION · Install and retire an application

[Project scenarios](../README.md) · [bmforge-installation](../../../.agents/skills/bmforge-installation/references/specification.md) `0.5.0` · [Pin](../../../.agents/bmforge/lock.json)

DevLog uses this component for [UC-01](../UC-01.md).

## Use case

An operator installs a release, upgrades it and eventually removes owned state. A failed upgrade must not record the attempted version as successful.

[Analysis](#analysis) · [Design](#design) · [Artifacts](#artifacts) · [Acceptance](#acceptance)

## Analysis

The operator selects a role. Installation checks prerequisites, applies owned resources and records success last. Credential retirement is a separate decision.

## Design

Use the project lifecycle scripts and installation manifest. Preserve credentials on ordinary removal and require confirmation for decommissioning.

## Acceptance

In a disposable installation, verify the recorded version, force an upgrade failure and verify the previous record. Check removal and credential retention separately.

See [local results and outstanding live checks](../UC-01.md#acceptance).

## Artifacts

[Installer](../../../scripts/deploy.py), [install](../../../scripts/install.sh), [upgrade](../../../scripts/upgrade.sh), [uninstall](../../../scripts/uninstall.sh), [native tests](../../../tests/test_deployment.py) and [resource tests](../../../tests/test_container.py).
