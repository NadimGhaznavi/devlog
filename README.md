# DevLog

Track time spent working in GitHub repositories, from the command line to daily reports.

[Project website and documentation](https://devlog.osoyalce.com/)

For the server image and cluster database, see the
[container runbook](docs/container.md) and [design and checks](docs/up/UC-01.md).
The server runs only on K3s. Native clients use ZMQ. For older servers, review the
[migration instructions](docs/container.md#existing-devlog-data).

Run `dl close` inside a repository to complete its running or paused task and
keep the tracked time without a commit or merge. Both client and server need
support for `close`.

Run `dl cancel` inside a repository to delete its running or paused task and all
of that task's tracked time. Completed tasks are retained. Git commits and
working files are unchanged. If another repository's task is running, it keeps
running. Both the client and server must support the command.

## Development

Create a persistent development environment with the client, server and test
dependencies, then run tests from the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[server,dev]'
.venv/bin/python -m pytest
```

The `.venv` directory is ignored by Git. Database integration tests require
`DEVLOG_TEST_DB_SOCKET` pointing to an explicitly disposable MariaDB instance;
otherwise those tests are skipped. Never point it at a production database.
