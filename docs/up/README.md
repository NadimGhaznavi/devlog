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

## Active minutes and task descriptions

[DevLog #5](https://github.com/NadimGhaznavi/devlog/issues/5) ·
[Tracking work](../../pages/tracking-work.md) · [Close after a branch change](#closing-work-after-a-branch-change)

A developer needs to see the same outcome and active time on the daily
report, project history and task detail. The [CLI](../../devlog/cli.py)
checks the description before connecting. [Tracking](../../devlog/activity/Tracking.py)
rejects missing or blank descriptions before calling the database. Extra
fields still fail the request. Closing without Git stores the description
separately from status and leaves the commit ID empty.

**Finding on v2.1.3.** Start at minute zero, pause at three, resume at
eight and close at ten. The stored intervals add up to 300 seconds.
MariaDB rounded the task row to 0.0833 hours, equivalent to 299.88 seconds,
so the report displayed four minutes. At 59.999999 seconds the same
calculation rounded up to a full displayed minute. A request without a
description also returned a generic error.

**Passed in isolation on 26 December 2026 UTC.** The candidate based on
`37ef782` sums microseconds in [TaskDb](../../devlog/interface/TaskDb.py)
and converts to hours in Python after reading the result. No schema or
stored time changed. The [database checks](../../tests/test_database.py)
cover both sides of a minute boundary. [HTTP checks](../../tests/test_http.py)
reload the daily report and task details twice. The five-minute task and
two one-minute Git tasks total seven minutes. Description, completed
status and both Git subjects survive. [Transport checks](../../tests/test_transport.py)
verify a description-specific rejection and unchanged running and paused
tasks. The suite passed 365 cases with socket-only MariaDB and skipped
20 optional browser cases. Release and deployed verification remain open.

## Walleye release review

From v2.1.3 through the [iteration 34 fixes](#active-minutes-and-task-descriptions),
only the service's close validation and duration reads changed at runtime.
Keep validation in both the CLI and service. The CLI can reject a bad
description before connecting, while the service must handle independent
clients. History, daily totals and date-filtered lists share the conversion
after summing microseconds. Their interval selection rules remain distinct.
The schema, stored intervals, transport format and deployment inputs are
unchanged. No migration or credential change is needed.

Keep the private Git remotes for [branch transitions](#closing-work-after-a-branch-change),
socket-only MariaDB for precision and transaction tests, and loopback HTTP
and ZeroMQ for independent client checks. Browser tests exercise navigation,
charts and editing. Lifecycle fixtures cover native client recovery, server
packaging, TLS and publisher receipts. No tests, helpers or dependencies
were retired. The release checkpoint records the exact candidate and rerun.

After BMOps verifies the tagged digest and placement, compare an actual
closed task's intervals with daily, project and detail views. Verify timer
continuity and the previous image before removing temporary operator access.
Keep simulated timing in the isolated tests.

## Shared capabilities

- [Track project work through DevLog](components/dl.md) covers automatic task tracking and operation approvals.
- [BMForge 0.36.2 skill review](bmforge-review.md) covers the installed pins, application differences and local checks.

[Component scenarios](components/) describe the selected capabilities.
A starter records an expected behaviour for review. It proves neither
implementation nor deployment. Link these pages from application scenarios
and add a return link to each contributing component page.

Use repository-relative Markdown links. Check both directions when files
move. Keep the decision source, observation and acceptance result distinct.
