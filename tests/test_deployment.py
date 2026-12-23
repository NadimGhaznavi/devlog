import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from devlog.constants.DDevLog import DDevLog


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("devlog_deploy", Path(__file__).parents[1] / "scripts/deploy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base = tmp_path / "production"
    base.mkdir()
    unit = tmp_path / "devlog.service"
    monkeypatch.setattr(module, "BASE", base)
    commands = []

    def run(*args, **kwargs):
        commands.append(tuple(args[0]) if len(args) == 1 and isinstance(args[0], list) else args)
        if len(args) >= 4 and args[1:3] == ("-m", "venv"):
            (Path(args[3]) / "bin").mkdir(parents=True)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(module, "run", run)
    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(module.shutil, "which", lambda name: f"/usr/bin/{name}")
    return module, base, unit, commands


def test_client_install_requires_server_before_any_changes(deployment):
    module, base, unit, commands = deployment
    with pytest.raises(SystemExit) as error:
        module.main(["install"])
    assert error.value.code == 2
    assert list(base.iterdir()) == []
    assert commands == []


@pytest.mark.parametrize("host", ["192.168.1.20", "devlog.example.net", "devlog-box", "localhost"])
def test_client_install_saves_host_without_server_side_effects(deployment, monkeypatch, host):
    from devlog.interface.Configuration import Configuration

    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 0)
    # A client machine has no server executables installed.
    monkeypatch.setattr(module.shutil, "which", lambda name: "/usr/bin/git" if name == "git" else None)
    module.main(["install", "-server", host])
    config = Configuration(base / "conf/devlog.json")
    assert config.endpoint == f"tcp://{host}:31701"
    assert json.loads((base / "conf/installation.json").read_text()) == {"role": "client"}
    assert (base / "bin/dl").is_symlink()
    assert not (base / "bin/dl-server").exists()
    assert not (base / "conf/database.env").exists()
    assert not unit.exists()
    assert all(command[0] not in {"systemctl", "mariadb", "useradd", "groupadd", "runuser"} for command in commands)
    installs = [command for command in commands if "pip" in command]
    assert len(installs) == 1 and installs[0][-1] == str(module.SOURCE)


@pytest.mark.parametrize("host", ["", "https://host", "host:31701", "bad host", "-bad", "999.1.1.1", "0.0.0.0"])
def test_invalid_server_rejected_before_installation(deployment, host):
    module, base, unit, commands = deployment
    with pytest.raises(SystemExit) as error:
        module.main(["install", "-server", host])
    assert error.value.code == 2
    assert list(base.iterdir()) == []
    assert commands == []


def test_client_upgrade_preserves_host_and_role(deployment, monkeypatch):
    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 0)
    monkeypatch.setattr(module.shutil, "which", lambda name: "/usr/bin/git" if name == "git" else None)
    module.main(["install", "-server", "remote.example.net"])
    path = base / "conf/devlog.json"
    settings = json.loads(path.read_text())
    settings["zmq"]["port"] = 19701
    path.write_text(json.dumps(settings))
    config = path.read_bytes()
    previous = (base / "current").resolve()
    commands.clear()
    module.main(["upgrade"])
    assert (base / "current").resolve() != previous
    assert (base / "conf/devlog.json").read_bytes() == config
    assert json.loads((base / "conf/installation.json").read_text())["role"] == "client"
    assert all(command[0] not in {"systemctl", "mariadb", "useradd", "groupadd", "runuser"} for command in commands)
    assert not unit.exists()


def test_check_mode_requires_no_root_and_makes_no_changes(deployment, monkeypatch):
    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(module.shutil, "which", lambda name: "/usr/bin/git" if name == "git" else None)
    module.main(["install", "-server", "remote.example.net", "--check"])
    assert list(base.iterdir()) == []
    assert commands == []
    assert not unit.exists()


def test_client_install_creates_bmforge_identity(deployment, monkeypatch):
    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 0)
    monkeypatch.setattr(module.shutil, "which", lambda name: "/usr/bin/git" if name == "git" else None)
    module.main(["install", "-server", "remote.example.net"])
    assert (base / ".deployment-version").read_text() == DDevLog.VERSION + "\n"
    installed_constants = base / "devlog/constants/DDevLog.py"
    installed_text = installed_constants.read_text()
    assert f'VERSION: Final[str] = "{DDevLog.VERSION}"' in installed_text
    assert "CMDB_DATABASES = ()" in installed_text
    assert "CMDB_NETWORK = ()" in installed_text
    manifest = json.loads((base / ".installation-manifest.json").read_text())
    assert manifest["project"] == "DevLog"
    assert manifest["role"] == "client"
    assert manifest["files"] == [
        "devlog/constants/DDevLog.py", "bin/dl", "current", "conf/installation.json"
    ]
    assert len(manifest["releases"]) == 1
    assert not unit.exists()


def test_client_upgrade_then_uninstall_and_fresh_install(deployment, monkeypatch):
    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 0)
    monkeypatch.setattr(module.shutil, "which", lambda name: "/usr/bin/git" if name == "git" else None)
    module.main(["install", "-server", "devlog.example.net"])
    module.main(["upgrade"])
    manifest = json.loads((base / ".installation-manifest.json").read_text())
    assert len(manifest["releases"]) == 2
    assert manifest["role"] == "client"
    assert (base / ".deployment-version").read_text().strip() == DDevLog.VERSION
    commands.clear()
    module.main(["uninstall", "--check"])
    assert (base / "current").is_symlink()
    module.main(["uninstall"])
    assert not base.exists()
    assert not unit.exists()
    assert not any(c[0] in {"systemctl", "mariadb", "useradd", "groupadd"} for c in commands)
    module.main(["uninstall"])
    module.main(["install", "-server", "new.example.net"])
    assert json.loads((base / "conf/devlog.json").read_text())["client"]["host"] == "new.example.net"


def test_uninstall_unlinks_extra_symlinks_without_removing_external_files(deployment, monkeypatch, tmp_path):
    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 0)
    module.main(["install", "-server", "host.example.net"])
    external = tmp_path / "external"
    external.mkdir()
    (external / "keep").write_text("keep")
    (base / "external-link").symlink_to(external, target_is_directory=True)
    module.main(["uninstall"])
    assert (external / "keep").read_text() == "keep"


def test_corrupt_manifest_release_path_refused_before_host_changes(deployment, monkeypatch):
    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 0)
    (base / ".installation-manifest.json").write_text(json.dumps({
        "project": "DevLog", "role": "client", "files": [],
        "releases": ["releases/../../foreign"]
    }))
    with pytest.raises(RuntimeError, match="Unsafe managed release path"):
        module.main(["install", "-server", "host.example.net"])
    assert not (base / "current").exists()
    assert not unit.exists()
    assert commands == []


def test_package_version_mismatch_blocks_check_before_changes(deployment, monkeypatch, tmp_path):
    module, base, unit, commands = deployment
    source = tmp_path / "separate-source"
    (source / "devlog/constants").mkdir(parents=True)
    (source / "scripts").mkdir()
    (source / "scripts/check-cmdb.py").write_bytes(
        (module.SOURCE / "scripts/check-cmdb.py").read_bytes())
    (source / "devlog/constants/DDevLog.py").write_bytes(
        (module.SOURCE / "devlog/constants/DDevLog.py").read_bytes())
    (source / "pyproject.toml").write_text('[project]\nname = "devlog"\nversion = "9.9.9"\n')
    monkeypatch.setattr(module, "SOURCE", source)
    with pytest.raises(RuntimeError, match="differs from DDevLog.VERSION"):
        module.main(["install", "-server", "host.example.net", "--check"])
    assert list(base.iterdir()) == []
    assert commands == []


def test_symlinked_install_directory_is_rejected_before_mutation(deployment, tmp_path):
    module, base, unit, commands = deployment
    outside = tmp_path / "outside"
    outside.mkdir()
    (base / "releases").symlink_to(outside, target_is_directory=True)
    with pytest.raises(RuntimeError, match="Refusing symlinked installation path"):
        module.main(["install", "-server", "host.example.net", "--check"])
    assert list(outside.iterdir()) == []
    assert commands == []


@pytest.mark.parametrize("action", [["install", "-server", "host"], ["upgrade"], ["uninstall"]])
@pytest.mark.parametrize("artifact", ["conf/database.env", "bin/dl-server", "conf/installation.json",
                                     ".installation-manifest.json"])
def test_legacy_server_is_never_modified(deployment, monkeypatch, action, artifact):
    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 0)
    path = base / artifact
    path.parent.mkdir(exist_ok=True)
    original = json.dumps(dict(project="DevLog", role="server", releases=[], files=[]))
    path.write_text(original)
    for flags in (["--check"], []):
        with pytest.raises(RuntimeError, match="migrate to K3s"):
            module.main(action + flags)
    assert path.read_text() == original
    assert commands == []


def test_no_native_server_command(deployment):
    module, base, unit, commands = deployment
    with pytest.raises(SystemExit):
        module.main(["install-server"])
    assert not commands and not list(base.iterdir())


def test_failed_client_upgrade_keeps_last_release(deployment, monkeypatch):
    module, base, unit, commands = deployment
    monkeypatch.setattr(module.os, "geteuid", lambda: 0)
    module.main(["install", "-server", "host"])
    previous = (base / "current").resolve()
    version = (base / ".deployment-version").read_bytes()
    run = module.run

    def fail_validation(*args):
        if args[-1] == "--version":
            raise RuntimeError("client validation failed")
        return run(*args)

    monkeypatch.setattr(module, "run", fail_validation)
    with pytest.raises(RuntimeError, match="client validation failed"):
        module.main(["upgrade"])
    assert (base / "current").resolve() == previous
    assert (base / ".deployment-version").read_bytes() == version
