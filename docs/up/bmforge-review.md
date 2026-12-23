# BMForge 0.36.2 skill review

[Project scenarios](README.md) · [Project change review](components/project.md) · [Lock](../../.agents/bmforge/lock.json)

The maintainer requested an update and review of all installed skills.
The [manager](../../.agents/bmforge/manage.py) checks the 15 project-owned
bundles against BMForge main at `a5d8563a5089`. The version on each component
page identifies the pinned contract. Application markers identify the
version the implementation claims. A matching pin alone cannot establish
runtime compliance.

## Findings that affect release preparation

1. **Container checks fail on the previous scripts.** The new pin replaces
   `provision.sh` with separate provision and deprovision commands. The
   [helper test](../../tests/test_container.py) compares every script byte
   for byte. The [installer](../../scripts/deploy.py) also passes the old
   `creating_login` keyword and uses install, upgrade and uninstall actions.
   Copying only the Python helper would break that interface.
2. **Release review is incomplete.** The [project skill](../../.agents/skills/bmforge-project/SKILL.md)
   requires a checkpoint for the exact release candidate. The existing set
   lacks `bmforge-checkpoint`. DevLog’s [release script](../../scripts/new-release.sh)
   lacks the checkpoint record and distribution selection in the
   [new template](../../.agents/skills/bmforge-project/assets/release/scripts/new-release.sh).
   Review adoption separately and retain DevLog’s package version checks.
3. **Native installation differs from the new baseline.** DevLog uses a
   virtual environment per release. The new installer expects a managed
   `.venv` under the application base, dependency checks and deployed import
   probes. The [package definition](../../pyproject.toml) does not declare
   the UP diagram dependency `bmuml==1.2.0`. Decide on dependency and
   installer changes before claiming the new contract.

## Review by installed skill

| Skill and pin | DevLog evidence and follow-up |
| --- | --- |
| [Project 0.1.0](components/project.md) | The local manager now understands the split lifecycle templates. The [root instructions](../../AGENTS.md) still describe bootstrap stubs. Preserve the existing application scripts when planning release changes. |
| [UP docs 0.7.0](components/up-docs.md) | [UC-01](UC-01.md) links the cluster scenario to its tests. Its Mermaid diagram predates the BMUml convention. Several other component pages remain unverified starters. |
| [Installation 0.5.0](components/installation.md) | The installer declares 0.2.0. Check native role preservation, failed upgrades and cleanup before migration. |
| [Containerization 0.5.0](components/containerization.md) | All three prior scripts matched the old 0.3.0 bundle. The new bundle has four scripts and delegates workload upgrades to the orchestrator. |
| [Credentials 0.2.0](components/credentials.md) | The [helper](../../scripts/credentials.py) and container recipe share the database identity. Simulated providers exercise retention and confirmed retirement. Live providers were outside this review. |
| [DB server 0.6.0](components/db-server.md) | [DbMgr](../../devlog/interface/DbMgr.py) matches the pin byte for byte. PyMySQL is pinned to 1.2.0. No live TLS or collation audit was performed. |
| [Constants 0.1.0](components/constants.md) | [DDevLog](../../devlog/constants/DDevLog.py) owns version metadata. Keep this literal synchronized with package metadata. |
| [Localization 0.1.0](components/localization.md) | [Localizer](../../devlog/interface/Localizer.py) matches the pin. [Tests](../../tests/test_configuration_localization.py) cover the application catalogue. |
| [Git 0.1.0](components/git.md) | [Git.commit](../../devlog/interface/Git.py) deliberately records task completion between commit and push. Preserve that local behavior when comparing templates. |
| [HTTP 0.6.0](components/http.md) | [Server](../../devlog/server/main.py) declares 0.3.0. Review local time rendering across browser and server and apply gateway rules only if that routing is selected. |
| [Timeline 0.2.0](components/timeline.md) | [Editor](../../devlog/server/static/timing.js) declares 0.1.0. HTTP is installed and the [page](../../devlog/server/templates/history.html) uses 8.5.6. Check daylight-saving boundaries in a different browser timezone. |
| [Visualization 0.1.0](components/visualization.md) | The [report](../../devlog/server/templates/report.html) uses the specified Plotly.js 4.1.1. Browser rendering was outside this check. |
| [ZeroMQ 0.4.0](components/zmq.md) | [Server](../../devlog/zmq/ZMQServer.py) declares 0.3.0. [Transport tests](../../tests/test_transport.py) exercise malformed requests, recovery and Unicode. Review the selected TCP contract before changing the marker. |
| [GitHub Pages 0.2.0](components/github-pages.md) | [Site configuration](../../_config.yml) still declares 0.1.0 and uses Minimal Mistakes. The new contract specifies bmtheme. Theme adoption requires a separate site change. |
| [RCA 0.1.0](components/rca.md) | The [procedure](../../.agents/skills/bmforge-rca/SKILL.md) limits production access to authorized evidence collection. No remote investigation was needed. |

## Verification

From the project root, run `python3 .agents/bmforge/manage.py verify --project .`
for integrity and `python3 .agents/bmforge/manage.py check --project .` for
comparison with the local cache. Both passed on the updated working tree.
All 15 skill names matched the lock. Local Markdown targets in skill entry
points, shared process guides and component pages resolved. Parsing passed
for 28 bundled Python files, 30 SVGs and three JSON files. All 11 bundled
shell scripts passed syntax checks.

The configuration, HTTP, transport, timing, Git CLI and cluster suites
passed 135 tests with 36 database cases deselected. This review does not
certify a release, publication or deployment.
