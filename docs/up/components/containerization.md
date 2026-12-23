# UC-CONTAINERIZATION · Publish a tested release image

[Project scenarios](../README.md) · [bmforge-containerization](../../../.agents/skills/bmforge-containerization/references/specification.md) `0.7.0` · [Pin](../../../.agents/bmforge/lock.json)

DevLog uses this component for [UC-01](../UC-01.md).

## Use case

An operator selects a released tag and obtains a verified image digest. A publication that lacks a catalog record remains incomplete.

[Analysis](#analysis) · [Design](#design) · [Artifacts](#artifacts) · [Acceptance](#acceptance)

## Analysis

The builder identifies the release and tests it. The registry stores the image. The recorder associates its digest with the source.

## Design

Use the project recipe and publisher. Verify the digest and receipt before recording success. Provision resources separately from publication.

**Pinned references only** — [`container_tool.py`](../../../.agents/skills/bmforge-containerization/assets/scripts/container_tool.py) · [`container.md`](../../../.agents/skills/bmforge-containerization/assets/docs/container.md)

For MariaDB, match both manifests and grant access to one schema from each approved source.

The pinned template sets a 0022 umask for the Git clone so non-root image users can read the checkout. The project publisher is maintained separately.

## Acceptance

Exercise publication with fixtures. Simulate recorder failure and confirm a repeat verifies the receipt without rebuilding. Check TLS, grants and revocation for every declared source before schema removal.

See [local results and outstanding live checks](../UC-01.md#acceptance).

## Artifacts

[Recipe](../../../container.json), [image](../../../Containerfile), [publisher](../../../scripts/publish-container.sh), [provision](../../../scripts/provision-container.sh), [verify](../../../scripts/verify-container.sh), [deprovision](../../../scripts/deprovision-container.sh), [runbook](../../container.md) and [tests](../../../tests/test_container.py).
