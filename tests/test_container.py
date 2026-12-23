"""Exercise the real DevLog profiles with isolated resources and simulated providers."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from scripts import container_tool as container, credentials, deploy


ROOT = Path(__file__).resolve().parents[1]
HOSTS = ["10.42.0.0/255.255.0.0", "192.168.0.0/255.255.255.0"]


def test_project_recipe_and_pinned_helpers():
    cfg = container.recipe(ROOT)
    assert cfg["project"] == "NadimGhaznavi/devlog"
    assert cfg["config"] == json.loads((ROOT / "conf/devlog.json").read_text())
    assert cfg["database"] == dict(name="devlog", host="db.lab.osoyalce.com", account_hosts=HOSTS)
    entry = credentials.manifest()["database"]
    assert entry == dict(cfg["database"], type="mariadb", namespace="devlog", vault="devlog-prod-database")
    for component in ("credentials", "containerization"):
        for path in (ROOT / f".agents/skills/bmforge-{component}/assets/scripts").iterdir():
            target = ROOT / "scripts" / path.name
            assert target.read_bytes() == path.read_bytes().replace(b"__PROJECT_SLUG__", b"devlog")
            if target.suffix == ".sh":
                assert os.access(target, os.X_OK)
    for name in ("install", "upgrade", "uninstall"):
        subprocess.run([ROOT / "scripts" / (name + ".sh"), "container-resources", "--help"],
                       check=True, capture_output=True)


def test_checkout_permissions_for_non_root_image(checkout, tmp_path, monkeypatch):
    repo, _ = checkout
    for name in ("docs/container.md", "Containerfile", "container.json", "bin/run"):
        path = repo / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("fixture")
    (repo / "bin/run").chmod(0o755)
    for args in (("add", "."), ("commit", "-m", "Image files"), ("tag", "v1.0.0")):
        subprocess.run(["git", *args], cwd=repo, check=True)
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", f"url.{repo.as_uri()}.insteadOf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "https://github.com/Example/Project.git")
    workspace = tmp_path / "private"
    previous = os.umask(0o077)
    try:
        workspace.mkdir()
        src = workspace / "src"
        container.checkout("Example/Project", "v1.0.0", src)
        (workspace / "receipt").touch()
    finally:
        os.umask(previous)
    assert workspace.stat().st_mode & 0o777 == 0o700
    assert (workspace / "receipt").stat().st_mode & 0o777 == 0o600
    assert (src / "docs").stat().st_mode & 0o777 == 0o755
    assert (src / "docs/container.md").stat().st_mode & 0o777 == 0o644
    assert (src / "bin/run").stat().st_mode & 0o777 == 0o755


@pytest.mark.parametrize("hosts", [[], ["%"], ["0.0.0.0/0"], ["192.168.0.0/24"],
                                   HOSTS * 2, HOSTS + ["10.42.1.1"]])
def test_reject_unsafe_or_overlapping_hosts(hosts):
    for helper in (credentials, container):
        with pytest.raises(ValueError):
            helper.account_hosts(hosts)


@pytest.fixture
def dba(tmp_path):
    ca = tmp_path / "test-ca"
    ca.touch()
    options = tmp_path / "client.cnf"
    options.write_text(f"[client]\nssl-ca={ca}\n")
    options.chmod(0o600)
    return options


def test_admin_and_credential_connections_require_tls(dba):
    for helper in (container, credentials):
        command = helper.database_client("db.lab.osoyalce.com", dba)
        assert {"--ssl", "--tls-version=TLSv1.3", "--ssl-verify-server-cert", "--protocol=tcp",
                "--port=3306", "--host=db.lab.osoyalce.com", f"--ssl-ca={dba.parent}/test-ca"} <= set(command)
    dba.write_text("[client]\n")
    for helper in (container, credentials):
        with pytest.raises(ValueError, match="ssl-ca"):
            helper.database_client("db.lab.osoyalce.com", dba)


@pytest.mark.parametrize("command", [
    ["verify-container.sh"], ["upgrade.sh", "container-resources", "--check"],
    ["upgrade.sh", "container-resources"],
])
def test_verify_requires_existing_tree_without_dba(tmp_path, command):
    result = subprocess.run([ROOT / "scripts" / command[0], *command[1:]],
                            env={**os.environ, "HOME": str(tmp_path)}, capture_output=True, text=True)
    assert result.returncode == 1
    assert "Missing or invalid resource directory" in result.stderr
    assert not (tmp_path / ".local").exists()


def test_resource_lifecycle(tmp_path, dba, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / ".local/share/bmcontainers/devlog"
    monkeypatch.setattr(deploy, "load_helper", {"container_tool": container}.__getitem__)
    monkeypatch.setitem(sys.modules, "credentials", credentials)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    vault, delivery, accounts, grants = {}, {}, {}, set()
    events = []
    marker = None
    fail_at = None

    def sql(client, statement):
        nonlocal marker
        host = next((h for h in HOSTS if h in statement), None)
        if statement.startswith("SELECT DEFAULT"):
            return "utf8mb4\tutf8mb4_unicode_ci" if marker else ""
        if statement.startswith("SELECT HEX"):
            return marker
        if statement.startswith("SELECT 1"):
            return "1" if host in (grants if "mysql.db" in statement else accounts) else ""
        events.append(statement.split()[0])
        if statement.startswith("INSERT"):
            marker = statement.split("'")[1].upper()
        elif statement.startswith("GRANT"):
            assert host in accounts and "SELECT, INSERT, UPDATE, DELETE ON `devlog`.*" in statement
            grants.add(host)
        elif statement.startswith("REVOKE"):
            grants.remove(host)
        elif statement.startswith("DROP DATABASE"):
            assert not grants
            marker = None

    def command(args, *, data=b""):
        if args[0] == "ipa":
            if args[1] == "vault-del":
                vault.clear()
            else:
                assert args[1] == "vault-add"
            return b""
        assert args[0] == "mariadb"
        if data.startswith(b"SELECT Host"):
            return b"\n".join(h.encode() + b"\tmysql_native_password\t" + v + b"\tANY"
                              for h, v in accounts.items())
        h = next(h for h in HOSTS if h.encode() in data)
        if h == fail_at:
            raise ValueError("injected failure")
        if data.startswith(b"DROP USER"):
            assert not grants and marker is None
            del accounts[h]
        else:
            assert b"REQUIRE SSL" in data
            accounts[h] = re.search(rb"USING '([^']+)'", data)[1]
        return b""

    def target(key, namespace, owner):
        def write(value):
            if value is None:
                delivery.clear()
            else:
                delivery[key] = value
        return key, delivery.get(key), write

    monkeypatch.setattr(container, "sql", sql)
    monkeypatch.setattr(credentials, "command", command)
    monkeypatch.setattr(credentials, "lookup", lambda item, owner: vault.get(item["vault"]))
    monkeypatch.setattr(credentials, "vault_data", lambda name, value: vault.update({name: value}))
    monkeypatch.setattr(credentials, "cluster_target", target)

    def invoke(action, *args):
        argv = [action, "container-resources", *args]
        if action != "upgrade":
            argv += ["--dba-file", str(dba)]
        deploy.container_lifecycle(deploy.arguments(argv)[1])

    with pytest.raises(ValueError, match="Missing or invalid resource directory"):
        invoke("upgrade", "--check")
    invoke("install", "--check")
    assert not (events or accounts or vault or delivery or root.exists())
    invoke("install")
    assert set(accounts) == grants == set(HOSTS) and len(set(accounts.values())) == 1
    original = delivery.copy()
    settings = root / "conf/devlog.json"
    settings.write_text("{}")
    invoke("install")
    before = events.copy()
    invoke("upgrade", "--check")
    invoke("upgrade")
    assert events == before
    delivery.clear()
    with pytest.raises(ValueError, match="Missing or inconsistent delivery"):
        invoke("upgrade")
    delivery.update(original)
    assert settings.read_text() == "{}" and delivery == original
    assert events.count("INSERT") == 1
    for index in (0, 1):
        fail_at = HOSTS[index]
        with pytest.raises(ValueError, match="injected failure"):
            credentials.prepare("rotate", dba, key="database")[0]()
        assert delivery == original
        fail_at = None
        invoke("install")
        assert len(set(accounts.values())) == 1
        assert (delivery == original) == (index == 0)
    original = delivery.copy()
    valid = accounts[HOSTS[1]]
    accounts[HOSTS[1]] = b"foreign"
    with pytest.raises(ValueError, match="unverified"):
        invoke("install")
    assert delivery == original
    accounts[HOSTS[1]] = valid
    invoke("uninstall", "--check")
    monkeypatch.setattr("builtins.input", lambda prompt: "wrong")
    with pytest.raises(ValueError, match="Confirmation"):
        invoke("uninstall", "--decommission")
    assert root.exists() and grants == set(HOSTS)
    invoke("uninstall")
    invoke("uninstall")
    assert events[-3:] == ["REVOKE", "REVOKE", "DROP"]
    assert delivery == original and len(accounts) == 2 and not root.exists()
    invoke("install")
    assert delivery == original
    invoke("uninstall")
    monkeypatch.setattr("builtins.input", lambda prompt: "devlog")
    invoke("uninstall", "--decommission", "--check")
    assert vault and accounts
    fail_at = HOSTS[1]
    with pytest.raises(ValueError, match="injected failure"):
        invoke("uninstall", "--decommission")
    assert vault and delivery == original and set(accounts) == {HOSTS[1]}
    fail_at = None
    invoke("uninstall", "--decommission")
    invoke("uninstall", "--decommission")
    assert not (vault or accounts or delivery or root.exists())
    assert original["database"].decode() not in capsys.readouterr().out
    root.mkdir()
    with pytest.raises(ValueError, match="Unowned"):
        invoke("uninstall")


def test_publication_reuses_receipt_after_recorder_failure(tmp_path, monkeypatch):
    recorder = tmp_path / "recorder"
    recorder.touch(mode=0o700)
    monkeypatch.setattr(container, "RECEIPTS", tmp_path)
    cfg = container.recipe(ROOT)
    actions = []
    registry = "500"
    smoke_ok = False

    def checkout(project, tag, src):
        assert project == cfg["project"] and tag == "v1.2.3"
        src.mkdir()
        (src / "container.json").write_text(json.dumps(cfg))
        return "a" * 40

    def run(*args, **kwargs):
        nonlocal registry
        if args[0] == str(recorder):
            if "record" not in actions:
                actions.append("record")
                raise ValueError("recorder unavailable")
            assert args[args.index("--digest") + 1] == "sha256:" + "b" * 64
            actions.append("record")
        elif args[0] == "podman":
            actions.append(args[1])
            if args[1] == "build":
                args[args.index("--iidfile") + 1].write_text("c" * 64)
            if args[1] == "run":
                assert "--read-only" in args and args[args.index("--network") + 1] == "none"
                if not smoke_ok:
                    raise ValueError("smoke failed")
            if args[1] == "push":
                args[args.index("--digestfile") + 1].write_text("sha256:" + "b" * 64)
                registry = "200"
        else:
            assert args[0] == "git" or list(args) == cfg["test"]
        return "1"

    monkeypatch.setattr(container, "checkout", checkout)
    monkeypatch.setattr(container, "registry_status", lambda *args: registry)
    monkeypatch.setattr(container, "run", run)
    with pytest.raises(ValueError, match="500"):
        container.publish(cfg, "v1.2.3", str(recorder))
    registry = "404"
    with pytest.raises(ValueError, match="smoke failed"):
        container.publish(cfg, "v1.2.3", str(recorder))
    assert actions == ["build", "run"]
    actions.clear()
    smoke_ok = True
    with pytest.raises(ValueError, match="recorder unavailable"):
        container.publish(cfg, "v1.2.3", str(recorder))
    container.publish(cfg, "v1.2.3", str(recorder))
    assert actions == ["build", "run", "version", "push", "pull", "record", "pull", "record"]
    (tmp_path / "devlog/v1.2.3/build-inputs").write_text("foreign")
    with pytest.raises(ValueError, match="conflicts"):
        container.publish(cfg, "v1.2.3", str(recorder))
