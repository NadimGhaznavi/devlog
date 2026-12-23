# DevLog implementation

One process, launched in K3s by the [server image](../Containerfile),
runs the standard-library HTTP display server on
`0.0.0.0:19700` and a socket-owning ZMQ REQ/REP thread on
`tcp://0.0.0.0:19701`.
The container uses verified TLS 1.3 to the cluster DNS endpoint. The
[container scenario](up/UC-01.md) covers ownership, delivery and checks.

```text
dl (local checkout) -- start/pause/close/cancel/commit metadata --> ZMQ worker
                                                     |
                                               activity/Tracking
                                                     |
                                                interface/TaskDb
                                                     |
                                                interface/DbMgr --> MariaDB
                                                     ^
HTTP report --> activity/Report ----------------------+
```

The CLI runs Git and release scripts on the local machine. `LocalRepository`
resolves the checkout and its GitHub identity. `CommitTask` checks that a task
exists before staging changes, coordinates the commit, and records completion
before pushing. For `dl merge`, the same task preflight and completion requests
surround a local `--no-ff` merge instead. Only a new merge commit is recorded;
the merge command does not push. `dl publish` invokes the repository's existing release script;
it is unrelated to the Git component's managed-file publication operation.
No release automation is invented or run by installation.

`LocalRepository.release_tags` reads local version tags and resolves their
commits. Annotated tags supply the tagger timestamp and, for the standard
`Release X.Y.Z: codename` annotation, the codename. Lightweight tags use the
commit's committer timestamp and have no codename. There is no automatic fetch.
`dl releases sync` passes each release through `activity/ReleaseSync` to the
existing ZMQ worker; `--dry-run` prints JSON without contacting the service.
`dl publish` snapshots existing tags and sends newly available version tags only
after its script returns success. Recording failure preserves the published
release and identifies sync as the recovery operation. Neither operation
changes task tracking state.

Domain SQL and atomic transitions belong to `interface/TaskDb.py`. A singleton
database row serializes mutations. Unique generated columns enforce one open
interval globally and one unfinished task per repository. Database transactions
roll back all changes if switching repositories fails. Every worker owns its
database connection; there is no shared connection or ORM.

`dl close "description"` sends the repository and a required `description`.
The client and service validate nonblank text against the same 16,384-byte
UTF-8 limit as commit messages. The service selects the unfinished task
under the tracker lock. The completion transaction stores the description
in `commit_message` and leaves `commit_sha` null. Older rows with both
fields null still display the task status in reports. Only the selected task's open interval ends. Closing a paused
task leaves its intervals and any other running task unchanged.

`dl cancel` resolves the current repository locally and asks `TaskDb` to remove
its unfinished task and intervals in one transaction under the same singleton
lock. A running task's tracker reference is cleared before deletion. Canceling
a paused task leaves another repository's running task intact. Completed tasks,
repository records and releases remain available, and Git is unchanged.

The additive `releases` table references `repositories` and stores the exact
tag name, optional codename, commit SHA, UTC release timestamp and server
recording timestamp. Its unique repository/tag key makes exact retries harmless;
changed metadata is a conflict. A repository-row lock serializes concurrent
recordings. Release writes use their own transaction and never lock or mutate
the tracker singleton. A schema administrator applies the reviewed SQL exported by
`python -m devlog.database --print-schema`. The workload checks the schema with
`--check` using the same DML-only login as the server.

`DbMgr.py` and `Localizer.py` are unchanged copies of their pinned canonical
templates. DevLog adapts the Git template with an `on_committed` callback between
the local commit and push to implement the user's explicitly agreed completion
boundary. The prescribed Git commands, module inventory, and managed-file
publication implementation are retained. No automatic pull or push retry is added.

Stable identifiers and configuration defaults live in domain-grouped constants.
English is the source message catalogue; the unchanged localizer supports future
supplied translations. Human UI labels and CLI application messages use stable
`DText` keys. Wire fields, statuses, Git output, and service logs stay untranslated.

The report uses Jinja2 autoescaping and browser-side Plotly.js **4.1.1** from the
exact approved CDN URL. If the chart cannot load, a link opens the Daily Task
Report for the selected end date. No frontend build, Python plotting package,
maps, or graph library is introduced.

Daily report rows include total hours and a `projects` mapping of repository
identities to hours. A `task_hours` mapping contains each project's positive task
durations for that day, ordered by task ID and combining resumed intervals.
The chart stacks these project hours into one bar per day, with consistent
project colors and patterns across date and repository filters, with a legend
below the Date label. The 20-color palette varies hue and lightness; later
groups use diagonal hatching or dots as a second cue for similar hues. Plotly's
native bar patterns appear in both stacks and legend symbols; CSS renders the
same cues in the daily table's larger 16 px project swatches. Both mappings use
the full repository list, before filtering. Each project
segment has a darker 4 px border and 2 px horizontal task separators matching
the border color; the separators follow the visible stacks when projects are
hidden using the legend.
Horizontal separator strokes use crisp rendering and a darkened
version of the project color, shared with the bar border, for visibility.

The 680 px Daily Tasks chart displays hover durations and totals above each bar
as `HH:MM`, rounded to the nearest minute. Each total is a keyboard-accessible
link to `/daily` for its date, with repository and range filters removed. Totals
continue to reflect visible projects when the legend changes. The main page's
separate Tasks section and daily-hours table have been removed.

Daily total links open `/daily`, which lists one local day's tasks across all
repositories and defaults to today in the configured timezone. It reuses the
Tasks template, adds a Project column and offers date and project filters.
`TaskHistory.daily` derives the project choices from the unfiltered local day's
recorded hours and stored releases, then filters rows and total time by the
selection. The default `*` includes all projects; changing to a date without
work or releases for the selected project resets the selection to all projects.
Chart segments link to `/tasks`, filtered by day and repository. `/tasks/<id>` presents the
complete task timeline through `activity/TaskHistory`.

`TaskHistory.list` reads task and release summaries in one database snapshot,
merges them in descending UTC timestamp order, then formats local times. This
preserves ordering during repeated daylight-saving hours. Release rows use a
distinct dark amber style, no task link and no duration. Release-only projects remain
selectable on Daily pages. Releases contribute nothing to hours or chart bars.

The application-owned form endpoint `POST /tasks/<id>/pause` validates a bounded
same-origin form and passes its timestamps through the configured report timezone.
Ambiguous local DST times
require an explicit offset. These routes retain report filters and locale.

`TaskDb.insert_pause` holds the same singleton lock used by CLI transitions. It
replaces one closed active interval with up to two remaining active intervals in
one transaction. Pauses remain gaps between active intervals, so there is no
schema migration or change to report calculations. Replacement interval IDs
reject repeated/stale edits. Open intervals and task/commit metadata remain
unchanged; the task timeline also shows gaps at either end of a completed task.

Completed task pages use the pinned `bmforge.timeline` specification 0.1.0:
vis-timeline 8.5.6 standalone UMD JavaScript and matching CSS, loaded from their
versioned unpkg.com URLs. The app-owned adapter maps stable string interval IDs
to editable ranges and neighboring work/completion events to locked items.
vis-timeline owns selection, the axis, dragging and resizing. The adapter fits
the task and completion marker on load and snapshot refresh; pan/zoom is disabled. Its XSS
protection remains enabled, and application labels use DOM `textContent`.
`TaskHistory.read(include_editor=True)` supplies explicit-offset timestamps with
persisted precision, a revision digest, context and a server snapshot time.
The timeline and precise keyboard form deliberately use UTC; the recorded
interval list retains the configured report timezone. Durations mean elapsed time.

Completed drag/resize gestures and precise form saves share one persistence path.
The vis callback accepts canonical values only after server acknowledgement;
cancellation and failure settle it with null. The accepted snapshot refreshes
the ranges, context, total and recorded intervals. The precise form has explicit
Save/Cancel actions; create/delete and group movement are disabled. Uncertain
writes and stale edits trigger one authoritative read before further editing,
without retrying the write. Failed reads leave the editor blocked with a reload link.

`GET /tasks/<id>/timing` returns the authoritative task snapshot for recovery.
`POST /tasks/<id>/timing` accepts bounded, same-origin JSON and returns the accepted
task snapshot after persistence. `TaskHistory` validates
the payload and explicit timestamp offsets; `TaskDb.save_timing` holds the existing
singleton write lock, verifies the loaded revision and completed state, validates
interval order, the fixed completion bound and overlaps against all other tasks, then updates the existing
intervals in one transaction. Commit and lifecycle events remain unchanged; the
revision includes microseconds and all original interval IDs/timestamps. Task-list
date selection includes corrected intervals outside the original lifecycle span.
No schema change, frontend framework, build system or Python dependency is introduced.
The original pause endpoint remains available for unfinished-task forms and
existing clients. Completed interval records remain readable without JavaScript.

Pinned skill versions and source hashes are recorded in `.agents/bmforge/lock.json`.
There are no BMForge or reference-application imports at runtime.

Native machines run only the CLI. The client installer records ownership
and the last successful version under `/opt/prod/devlog`. It suppresses
server listener and database declarations in the installed CMDB inventory.
New installations use the ZMQ NodePort 31701. Upgrades keep the configured
endpoint. The installer refuses legacy server directories, including on
uninstall. See the [cutover procedure](container.md#existing-devlog-data).

The K3s pod receives a read-only Secret volume and a public CA. Each new
connection, including a worker reconnect, reads the current password file.
Healthy connections stay open. The operator owns provisioning and rotation.
The client never reads server credentials.
