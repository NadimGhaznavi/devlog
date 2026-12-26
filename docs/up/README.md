# Project scenarios

Start with a user or operator goal. Follow its analysis and design to the
files and checks that realize it. To work backwards, search this directory
for a file path or symbol, then read the use case on the matching page.

## Application goals

- [Recognize projects across reports](components/graphics.md) covers the
  Bear & Moose layout, project colors and Viperfish release review.

- [UC-01 · Run DevLog against the MariaDB cluster](UC-01.md).
  Operators can build the image and prepare access for both approved networks.
  The migrated history, live K3s web report and installed client's
  connection through the lab NodePorts have been verified.

- [Close work without a commit](../../pages/tracking-work.md). The
  [CLI](../../devlog/cli.py) sends the repository identity to
  [Tracking](../../devlog/activity/Tracking.py). [TaskDb](../../devlog/interface/TaskDb.py)
  completes the task under the tracker lock. [Database tests](../../tests/test_database.py)
  check reported time and [CLI tests](../../tests/test_git_cli.py) check Git state.
  [HTTP tests](../../tests/test_http.py) verify the saved description and
  active time in daily reports.

## Closing work after a branch change

[DevLog #4](https://github.com/NadimGhaznavi/devlog/issues/4) ·
[Tracking work](../../pages/tracking-work.md) · [Deployment](UC-01.md)

A developer who finishes verification on the next maintenance branch
must be able to close the same task. [LocalRepository](../../devlog/interface/LocalRepository.py)
identifies the project by its origin. A release commit, tag and branch
switch preserve that identity. The service closes the unfinished task
under the tracker lock. No Git write is needed.

**Passed on 26 December 2026 UTC.** On the working tree based on v2.1.3,
[the real CLI test](../../tests/test_git_cli.py) compared unchanged and
switched branches in disposable repositories with a loopback service and
socket-only MariaDB. Running and paused tasks closed once with a description.
The CLI rejected a second close. Local refs, staged and untracked work,
remote main and the other running task were preserved. No release was
published. The 2.1.0 incident's service version remains unknown.
The current CLI requires a description, so a bare close is not a valid retry.

## Shared capabilities

- [Track project work through DevLog](components/dl.md) covers automatic task tracking and operation approvals.
- [BMForge 0.36.2 skill review](bmforge-review.md) covers the installed pins, application differences and local checks.

[Component scenarios](components/) describe the selected capabilities.
A starter records an expected behaviour for review. It proves neither
implementation nor deployment. Link these pages from application scenarios
and add a return link to each contributing component page.

Use repository-relative Markdown links. Check both directions when files
move. Keep the decision source, observation and acceptance result distinct.
