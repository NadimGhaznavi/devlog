# DevLog container runbook

DevLog runs HTTP and ZeroMQ together as UID/GID 65532. Keep one active
server during cutover. The image contains the server and schema tools.
Git operations stay on the developer's machine. The resource profile below
runs as the operator on Sally and leaves the native installation alone.

The publisher keeps its workspace private (0700) and uses umask 0022
only for the Git clone. This lets UID 65532 read the copied files in the
image. Keep credentials outside the build context.

## Prepare resources

Confirm the intended Kerberos principal and realm, FreeIPA Vault access,
Kubernetes context and existing `devlog` namespace. Restrict Secret access
and verify encryption at rest. Check the DBA can inspect accounts, grants
and schemas and manage only the intended resources. Keep the operator's
MariaDB option file outside the checkout and resource tree, mode 0600.
Under `[client]` include the DBA login and one unquoted absolute
`ssl-ca=/etc/ipa/ca.crt` line. Set `dba` to that file's absolute path.

Both [container.json](../container.json) and [credentials.json](../credentials.json)
target `db.lab.osoyalce.com:3306`. The dedicated schema and username are
`devlog`. Confirm the source addresses MariaDB sees after NAT match the LAN
`192.168.0.0/24` and pod network `10.42.0.0/16`. Both accounts require SSL
and share one Vault password. The source set is part of ownership. Stop
on conflicting markers, vaults, existing logins or an unowned schema.

Run previews before separately authorized changes. Previews contact providers.

```sh
scripts/provision-container.sh --check --dba-file "$dba"
scripts/provision-container.sh --dba-file "$dba"
scripts/verify-container.sh
```

Install provisions the credential first, then the owned database, DML grants
and private `~/.local/share/bmcontainers/devlog/` tree. Repeat installs keep
edited `conf/devlog.json`. Upgrade verifies resource identity and delivery.
Verification needs no DBA file and does not inspect live grants or schema.
The existing install, upgrade and uninstall commands with the
`container-resources` profile delegate to provision, verify and deprovision.
Both upgrade forms are read-only. The legacy `scripts/provision.sh`
entry point also runs the new provisioning flow, including credentials. For interrupted rotations inspect both logins and preview
`scripts/credentials.sh provision --check --key database --dba-file "$dba"`
before reconciliation. Restart the workload separately after rotation.

## Initialize a fresh database

The app has SELECT, INSERT, UPDATE and DELETE. Use a schema administrator
for DDL. Inspect the exported SQL from the intended release, verify the
ownership marker and confirm the target is empty apart from that marker.
These commands are for a **new** schema only.

```sh
.venv/bin/python -m devlog.database --print-schema > devlog-schema.sql
mariadb --defaults-file="$dba" --protocol=tcp --host=db.lab.osoyalce.com \
  --port=3306 --ssl --ssl-ca=/etc/ipa/ca.crt --ssl-verify-server-cert \
  --tls-version=TLSv1.3 devlog < devlog-schema.sql
```

## Existing DevLog data

Back up and rehearse a restore before changing anything. Stop writers for
the final snapshot. For a cluster move, initialize the new schema as above.
Copy named, non-generated columns only, retaining IDs and UTC timestamps.
Load repositories before releases and tasks, then intervals. Update the
existing singleton in tracker_state last. Preserve the target bmforge_owner
row. Compare row counts, open intervals, task IDs, commit SHAs, release
tags and daily totals before directing clients to the new service.

For an **in-place 1.0.0 schema upgrade**, review the
[one-time SQL](../deploy/container/upgrade-1.0.0.sql) against the actual
tables first. Test on a quiescent restored copy. Check for repository
identities that would collide under the new collation. Resolve conflicts
before any DDL.

```sql
SELECT CONVERT(identity USING utf8mb4) COLLATE utf8mb4_unicode_ci AS new_identity,
       COUNT(*) AS copies
FROM repositories GROUP BY new_identity HAVING COUNT(*) > 1;
```

The operator selects the target database explicitly and applies the script
only after review. DDL commits independently. Restore from backup on partial
failure. The script preserves case-sensitive tags with a generated binary
key. Initialization never converts existing columns.

Native server support has ended. The client installer refuses to change an
old server directory, even during uninstall. Keep its backup and original
release tools until the K3s service and migrated records have been verified.
Never use the old server uninstaller as a migration step. It drops local data.
Install clients with `scripts/install.sh -server devlog.lab.osoyalce.com`.
New installs use port 31701. Check existing client settings after cutover.

## Deploy to lab-islands

Use the [Service](../deploy/k3s/service.yaml) and single-replica
[Deployment](../deploy/k3s/deployment.yaml) after publication and migration.
FreeIPA resolves `devlog.lab.osoyalce.com` to Wintermute's LAN address
`192.168.0.239`. NodePort forwards both TCP ports to the ready pod on
Wintermute or Neuromancer. If Wintermute is unavailable, switch the DNS A
record to a reachable worker. A pod restart alone needs no DNS change.
Keep these unauthenticated ports on trusted networks. Cluster routing
can expose them on every reachable node.

The pod inherits the worker's lab DNS configuration (`dnsPolicy: Default`).
Both workers must resolve `db.lab.osoyalce.com` through their LAN resolvers.
DevLog does not use cluster-local DNS names.

Confirm the old server is stopped and the DevLog namespace, Secret and
schema are ready. On first setup create the public CA ConfigMap and Service.

```sh
kubectl --context lab-islands -n devlog create configmap devlog-ca --from-file=ca.crt=/etc/ipa/ca.crt
kubectl --context lab-islands -n devlog create -f deploy/k3s/service.yaml
```

Set `image` to the verified BMConHub reference including `@sha256:` and the
digest. The manifest leaves the image unset so a missing selection fails.
Use `Recreate` to stop the previous worker before starting the next one.

```sh
kubectl set image --local -f deploy/k3s/deployment.yaml "devlog=${image:?set the verified image reference}" -o yaml |
  kubectl --context lab-islands -n devlog apply -f -
kubectl --context lab-islands -n devlog rollout status deployment/devlog --timeout=180s
curl -fsS http://devlog.lab.osoyalce.com:31700/health
dl --server tcp://devlog.lab.osoyalce.com:31701 status
```

Sally's interactive Bash sessions select `~/.config/devlog/devlog.json`
through `DEVLOG_CONFIG`. The file sets `client.host` to
`devlog.lab.osoyalce.com` and `zmq.port` to `31701`. The system file
`/opt/prod/devlog/conf/devlog.json` still points to the native server.
For an existing shell or automation, run
`export DEVLOG_CONFIG="$HOME/.config/devlog/devlog.json"`.
An explicit `--server` or `DEVLOG_ENDPOINT` takes precedence.
Run `dl status` without flags and compare with the web report on port 31700.
On failure inspect pod events, image access, mounts and readiness. Restore
the previous verified digest if compatible. During initial cutover, scale
the Deployment to zero before considering a return to the native service.

## Workload checks

Use the published digest and a read-only root filesystem. Supply read-only
mounts readable by UID 65532. Keep all DBA files and private CA keys off
the workload.

| Input | Container path |
| --- | --- |
| Public lab CA bundle (`DB_SSL_CA`) | `/etc/ipa/ca.crt` |
| Secret `devlog/devlog-database`, key `value` (`DB_PASSWORD_FILE`) | `/run/secrets/devlog-database/value` |
| Optional non-secret configuration | `/opt/prod/devlog/conf/devlog.json` |

The server accepts only the declared cluster endpoint, username and schema.
It rejects `DEVLOG_DATABASE_ENV`, `DB_SOCKET` and inline `DB_PASSWORD`.
New connections reread the mounted Secret. Restart after rotation to
replace any long-lived sessions. Run `python -m devlog.database --check`
with the mounted inputs to verify collation and table access without DDL.
A missing CA, wrong hostname, expired certificate or protocol below TLS 1.3
must fail. Verify `CURRENT_USER()`, `Ssl_version`, `Ssl_cipher` and grants
from both approved sources and confirm an undeclared source is denied.
Expose TCP 19700 for HTTP and TCP 19701 for native clients on trusted networks.
Check HTTP `/health` returns 200 and all three components are healthy.
Check a known task in the report and use `dl status` before switching writers.
Keep the original database intact for rollback. Reconcile any writes before
switching back. Publishing and provisioning do not deploy workloads.

## Removal

**Uninstall destroys the managed schema and resource tree.** Stop writers,
back up data, unmount resources and inspect the complete preview first.

```sh
scripts/deprovision-container.sh --check --dba-file "$dba"
scripts/deprovision-container.sh --decommission --check --dba-file "$dba"
```

Omitting `--check` applies the selected operation. Ordinary removal retains
both logins, Secret and Vault entry. Confirmed decommission revokes them
last, including after earlier removal. Keep the manifests for that purpose.

## Publish an existing release

The publisher needs Git, Python 3.13 with venv, Podman, curl and access to
the locked wheels. The [release test](../scripts/test-release.sh) uses an
isolated Python environment. The image smoke test runs `--version` offline.
Publish a release on Sally with `scripts/publish-container.sh TAG`. Use
the exact GitHub tag. Set `BMCONHUB_RECORDER` to the absolute executable
path of BMConHub's `scripts/record-publication` with its Python environment
active. Keep the existing publisher certificate, key, CA and writer
credential in their private stores. Use the default recorder credential
file unless the site provides a configured recorder command.

## Diagnose a failed release

| Last completed stage | Evidence and recovery |
| --- | --- |
| Checkout | Compare the remote tag's commit with the expected release. Inspect that commit's container.json, Containerfile and this document. |
| Tests or build | Check the released test command, pinned inputs and target platform. The test copy is separate from the image context. |
| Smoke test | Check the image entry point with the configured arguments, no network and a read-only root. |
| Push | Inspect the release receipt and the registry manifest. Never overwrite an existing tag or invent a lost digest. |
| Pull or record | Restore access to the registry or catalog and repeat the publication command. A matching receipt skips the build and push. |

Receipts live on Sally in
`~/.local/state/bmconhub/publications/devlog/TAG/`. Match the commit,
platform and timestamp in `build-inputs`, the Podman version and the digest
against the catalog. A missing or conflicting receipt requires reconciliation
with the original publication evidence. Report failures without secrets.
