#!/usr/bin/env python3
"""Manage a native DevLog client or its separate container resources."""

import argparse
import ipaddress
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from typing import Final


SOURCE = Path(__file__).resolve().parents[1]
BASE = Path("/opt/prod/devlog")
ACCOUNT = "devlog"
CLIENT_PORT: Final[int] = 31701
MANIFEST = ".installation-manifest.json"
VERSION_MARKER = ".deployment-version"
CONSTANTS = Path("devlog/constants/DDevLog.py")
BMFORGE_COMPONENT = {"id": "bmforge.installation", "spec_version": "0.2.0"}
CONTAINER_RESOURCES = True


def reject_installed_path_symlinks():
    """Do not write through symlinked installation-owned directories."""
    for path in (BASE, BASE / "bin", BASE / "releases", BASE / "conf",
                 BASE / "devlog", BASE / "devlog/constants"):
        if path.is_symlink():
            raise RuntimeError(f"Refusing symlinked installation path: {path}")


def load_helper(name):
    path = SOURCE / "scripts" / (name + ".py")
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"Expected a regular helper at {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


def package_version():
    """Check packaging against literal CMDB metadata before any host changes."""
    checker = load_helper("check-cmdb")
    data = checker.validate((SOURCE / CONSTANTS).read_text(encoding="utf-8"),
                            "DevLog", CONSTANTS.as_posix())
    version = tomllib.loads((SOURCE / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if version != data["VERSION"]:
        raise RuntimeError(f"Package version {version} differs from DDevLog.VERSION {data['VERSION']}")
    return version


def atomic_write(path, contents):
    """Keep each installed metadata file coherent if interrupted."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".devlog-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(contents)
            os.fchmod(handle.fileno(), 0o644)
        Path(temporary).replace(path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def ownership():
    """Read only this application's existing manifest; never trust arbitrary paths."""
    path = BASE / MANIFEST
    if not path.exists():
        return None
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Installation ownership manifest must be a regular file")
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("project") != "DevLog"
            or not isinstance(data.get("releases"), list)
            or not isinstance(data.get("files"), list)):
        raise RuntimeError("Installation ownership manifest is invalid")
    for entry in data["releases"]:
        relative = Path(entry) if isinstance(entry, str) else Path("")
        if (len(relative.parts) != 2 or relative.parts[0] != "releases"
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", relative.parts[1])):
            raise RuntimeError("Unsafe managed release path")
        target = BASE / relative
        if target.is_symlink():
            raise RuntimeError("Managed release directory cannot be a symlink")
    return data


def installed_inventory():
    """Native clients have no local listeners or databases."""
    source = (SOURCE / CONSTANTS).read_text(encoding="utf-8")
    lines = source.splitlines(keepends=True)
    for field in ("CMDB_DATABASES", "CMDB_NETWORK"):
        pattern = re.compile(rf"([ \t]*{field}[ \t]*=[ \t]*)\([^\r\n]*\)([ \t]*)(\r?\n?)")
        found = [(i, pattern.fullmatch(line)) for i, line in enumerate(lines)]
        matched = [(i, m) for i, m in found if m is not None]
        if len(matched) != 1:
            raise RuntimeError(f"Expected one simple, literal {field} CMDB declaration")
        index, match = matched[0]
        lines[index] = match.group(1) + "()" + match.group(2) + match.group(3)
    return "".join(lines).encode("utf-8")


def record_installation(role, version, release, previous_release, old_manifest):
    """Record the installed role, ownership and version only after activation succeeds."""
    releases = set(old_manifest.get("releases", ())) if old_manifest else set()
    for folder in (previous_release, release):
        if folder is not None:
            try:
                relative = folder.relative_to(BASE)
            except ValueError:
                continue
            if len(relative.parts) == 2 and relative.parts[0] == "releases":
                releases.add(relative.as_posix())
    files = [CONSTANTS.as_posix(), "bin/dl", "current", "conf/installation.json"]
    atomic_write(BASE / CONSTANTS, installed_inventory())
    atomic_write(BASE / "conf/installation.json", (json.dumps({"role": role}) + "\n").encode())
    record = {"project": "DevLog", "role": role,
              "files": files, "releases": sorted(releases)}
    atomic_write(BASE / MANIFEST, (json.dumps(record, indent=2) + "\n").encode())
    atomic_write(BASE / VERSION_MARKER, (version + "\n").encode())


def reject_native_server(manifest):
    """An old server must never be converted or removed by the client installer."""
    marker = BASE / "conf/installation.json"
    artifacts = (BASE / "bin/dl-server", BASE / "bin/dl-db-init", BASE / "conf/database.env")
    if ((manifest and manifest.get("role") == "server")
            or (marker.exists() and json.loads(marker.read_text()).get("role") == "server")
            or any(path.exists() or path.is_symlink() for path in artifacts)):
        raise RuntimeError("Legacy native server detected. Back up and migrate to K3s per docs/container.md")


def uninstall_client(manifest, check):
    if manifest is None:
        if (BASE / "current").is_symlink():
            raise RuntimeError("Legacy installation has no ownership manifest; upgrade before uninstalling")
        print("DevLog is not installed; nothing to uninstall.")
        return
    if manifest.get("role") != "client" or installed_role() != "client":
        raise RuntimeError("Expected a DevLog client installation")
    if check:
        print("uninstall: checks passed; no files changed.")
        return
    if os.geteuid() != 0:
        raise RuntimeError("Run this script with sudo")
    shutil.rmtree(BASE)
    print("DevLog client uninstalled.")


def server_host(value):
    """Validate an address without requiring DNS or a running server at install time."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        hostname = value.removesuffix(".")
        labels = hostname.split(".")
        if len(hostname) > 253 or re.fullmatch(r"[0-9.]+", hostname) or any(
            re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label) is None
            for label in labels
        ):
            raise argparse.ArgumentTypeError("-server must be an IPv4 address or hostname")
        return value
    if address.version != 4 or address.is_unspecified or address.is_multicast:
        raise argparse.ArgumentTypeError("-server must be a connectable IPv4 address or hostname")
    return str(address)


def container_lifecycle(args):
    """Preflight both owners before making changes. Never control the workload."""
    container = load_helper("container_tool")
    cfg = container.recipe(SOURCE)
    if cfg["repository"] != ACCOUNT or not cfg["database"]:
        raise ValueError("Expected DevLog container resources and database credentials")
    action = {"install": "provision", "upgrade": "verify", "uninstall": "deprovision"}[args.action]
    container.manage_resources(cfg, argparse.Namespace(
        action=action, check=args.check, dba_file=args.dba_file, decommission=args.decommission,
    ))


def arguments(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if CONTAINER_RESOURCES and len(argv) >= 2 and argv[1] == "container-resources":
        parser = argparse.ArgumentParser(description="Manage DevLog container resources", allow_abbrev=False)
        parser.add_argument("action", choices=("install", "upgrade", "uninstall"))
        parser.add_argument("profile", choices=("container-resources",))
        parser.add_argument("--check", action="store_true")
        if argv[0] != "upgrade":
            parser.add_argument("--dba-file", type=Path, required=True)
        if argv[0] == "uninstall":
            parser.add_argument("--decommission", action="store_true")
        parser.set_defaults(dba_file=None, decommission=False)
        return parser, parser.parse_args(argv)
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    client = actions.add_parser("install", help="Install only the dl client")
    client.add_argument("-server", "--server", required=True, type=server_host, metavar="HOST",
                        help=f"DevLog server IPv4 address or hostname (ZMQ NodePort {CLIENT_PORT})")
    actions.add_parser("upgrade", help="Upgrade the native client")
    actions.add_parser("uninstall", help="Remove the native client")
    for action in actions.choices.values():
        action.add_argument("--check", action="store_true", help="Validate without changing installed files")
        action.epilog = "For container resources use %(prog)s container-resources --help"
    return parser, parser.parse_args(argv)


def installed_role():
    marker = BASE / "conf/installation.json"
    if marker.exists():
        role = json.loads(marker.read_text())["role"]
        if role not in ("client", "server"):
            raise RuntimeError("Unknown DevLog installation role")
        return role
    raise RuntimeError("Cannot determine installation role from conf/installation.json")


def run(*command, **kwargs):
    return subprocess.run(command, check=True, **kwargs)


def select_release(release):
    candidate = BASE / ".current-new"
    if candidate.is_symlink():
        candidate.unlink()
    candidate.symlink_to(release)
    candidate.replace(BASE / "current")


def main(argv=None):
    parser, args = arguments(argv)
    if sys.version_info < (3, 11):
        parser.error("DevLog requires Python 3.11 or later")
    if getattr(args, "profile", None) == "container-resources":
        os.umask(0o077)
        try:
            return container_lifecycle(args)
        except (OSError, KeyError, ValueError, TypeError, subprocess.SubprocessError) as error:
            parser.exit(1, f"Container resources failed: {error}\n")
    reject_installed_path_symlinks()
    previous_manifest = ownership()
    reject_native_server(previous_manifest)
    current = BASE / "current"
    if args.action == "upgrade" and not current.is_symlink():
        parser.error("Run scripts/install.sh -server HOST first")
    if args.action == "install" and (current.exists() or current.is_symlink()):
        parser.error("DevLog is already installed; use scripts/upgrade.sh")
    if current.is_symlink() and not current.resolve().is_dir() and args.action == "upgrade":
        raise RuntimeError("Installed current release is missing; inspect the installation")
    if args.action == "uninstall":
        return uninstall_client(previous_manifest, args.check)
    role = installed_role() if args.action == "upgrade" else "client"
    version = package_version()
    if args.action == "install" and previous_manifest is None:
        if (BASE / CONSTANTS).exists() or (BASE / CONSTANTS).is_symlink():
            raise RuntimeError("Unowned CMDB constants exist; refusing overwrite")
    if previous_manifest and not previous_manifest.get("removed"):
        if args.action == "install":
            raise RuntimeError("Active ownership manifest exists; inspect installation before reinstall")
        if previous_manifest.get("role") != role:
            raise RuntimeError("Existing manifest belongs to a different installation role")
    if shutil.which("git") is None:
        parser.error("Required executable is missing: git")
    if args.check:
        if args.action == "upgrade":
            config = BASE / "conf/devlog.json"
            if not config.is_file():
                raise RuntimeError("Cannot upgrade without installed configuration")
        print(f"{args.action}: {role} version {version} checks passed; no files changed.")
        return
    if os.geteuid() != 0:
        parser.error("Run this script with sudo")
    os.umask(0o022)
    previous_release = current.resolve() if current.is_symlink() else None
    for name in ("conf", "bin", "releases"):
        (BASE / name).mkdir(parents=True, exist_ok=True)
    config = BASE / "conf/devlog.json"
    if not config.exists():
        if args.action == "upgrade":
            raise RuntimeError("Existing DevLog configuration is missing")
        shutil.copyfile(SOURCE / "conf/devlog.json", config)
    values = json.loads(config.read_text())
    if args.action == "install":
        values.setdefault("client", {})["host"] = args.server
        values.setdefault("zmq", {})["port"] = CLIENT_PORT
        config.write_text(json.dumps(values, indent=2) + "\n")
    else:
        server_host(values["client"]["host"])
    release = BASE / "releases" / f"{version}-{time.time_ns()}"
    run(sys.executable, "-m", "venv", str(release / "venv"))
    python = release / "venv/bin/python"
    run(str(python), "-m", "pip", "install", "--disable-pip-version-check", str(SOURCE))
    run(str(release / "venv/bin/dl"), "--version")
    link = BASE / "bin/dl"
    if link.is_symlink():
        link.unlink()
    elif link.exists():
        raise RuntimeError(f"Refusing to replace non-symlink {link}")
    link.symlink_to("../current/venv/bin/dl")
    select_release(release)
    record_installation(role, version, release, previous_release, previous_manifest)
    print(f"DevLog {role} {version} {args.action} complete: {BASE / 'bin/dl'}")


if __name__ == "__main__":
    main()
