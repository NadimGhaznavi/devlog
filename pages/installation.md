---
title: "Installation"
layout: single
lang: en
locale: en-US
language_name: English
translation_key: devlog-installation
---

DevLog runs one server on K3s. Install the native `dl` client on each
machine where you work. Clients need Git and Python 3.11 or later.
Only the server needs MariaDB credentials.

## Server

Follow the [container runbook](https://github.com/NadimGhaznavi/devlog/blob/main/docs/container.md)
for credential provisioning, schema preparation and deployment. Back up
any legacy native server and follow the migration instructions before
cutover. The client installer refuses to change an old server installation.

## Native client

From a release checkout, run the following commands with your K3s host.

```bash
sudo ./scripts/install.sh -server devlog.lab.osoyalce.com
export PATH="/opt/prod/devlog/bin:$PATH"
dl status
```

Add the PATH setting to your shell profile. The installer sets `client.host`
and `zmq.port` in `/opt/prod/devlog/conf/devlog.json`. New clients use
NodePort **31701**. Open reports on **31700**. Keep both ports on trusted
networks. Check `DEVLOG_CONFIG` and `DEVLOG_ENDPOINT` for local overrides.

## Upgrade or remove a client

Use `sudo ./scripts/upgrade.sh` to preserve client settings. If the client
still points to a retired server, update its host and port explicitly.
Use `sudo ./scripts/uninstall.sh` to remove the client and its installed
configuration. Neither operation touches the cluster database.

Append `--check` to preview any of these client commands.

---

[Documentation index]({{ site.baseurl }}{% link index.md %})
