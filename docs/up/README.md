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

## Shared capabilities

- [Track project work through DevLog](components/dl.md) covers automatic task tracking and operation approvals.
- [BMForge 0.36.2 skill review](bmforge-review.md) covers the installed pins, application differences and local checks.

[Component scenarios](components/) describe the selected capabilities.
A starter records an expected behaviour for review. It proves neither
implementation nor deployment. Link these pages from application scenarios
and add a return link to each contributing component page.

Use repository-relative Markdown links. Check both directions when files
move. Keep the decision source, observation and acceptance result distinct.
