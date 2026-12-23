"""Resolve application configuration before constructing infrastructure."""

import ipaddress
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from devlog.constants.DDevLog import DDevLog
from devlog.constants.DNetwork import DNetwork
from devlog.constants.DTracking import DTracking


class Configuration:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get("DEVLOG_CONFIG", DDevLog.CONFIG_FILE))
        explicit = path is not None or "DEVLOG_CONFIG" in os.environ
        if explicit or self.path.exists():
            values = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(values, dict) or set(values) - {"http", "zmq", "client", "timezone"}:
                raise ValueError("Invalid DevLog configuration keys")
        else:
            values = {}
        self.bindings = {}
        for name, (default_host, default_port) in DNetwork.BINDINGS.items():
            setting = values.get(name, {})
            if not isinstance(setting, dict) or set(setting) - {"interface", "port"}:
                raise ValueError(f"Invalid {name} configuration")
            host, port = setting.get("interface", default_host), setting.get("port", default_port)
            if not isinstance(host, str) or ipaddress.ip_address(host).version != 4:
                raise ValueError(f"{name} interface must be an IPv4 address")
            if type(port) is not int or not 1 <= port <= 65535:
                raise ValueError(f"{name} port must be between 1 and 65535")
            self.bindings[name] = (host, port)
        if self.bindings["http"][1] == self.bindings["zmq"][1]:
            raise ValueError("HTTP and ZMQ require different ports")
        client = values.get("client", {})
        if not isinstance(client, dict) or set(client) - {"host", "timeout_ms"}:
            raise ValueError("Invalid client configuration")
        self.client_host = client.get("host", DNetwork.CLIENT_HOST)
        if not isinstance(self.client_host, str) or not self.client_host or any(
            c in self.client_host for c in "/: \t\n"
        ):
            raise ValueError("Client host must be an IPv4 address or hostname")
        self.timeout_ms = client.get("timeout_ms", DNetwork.TIMEOUT_MS)
        if type(self.timeout_ms) is not int or not 100 <= self.timeout_ms <= 60000:
            raise ValueError("Client timeout_ms must be between 100 and 60000")
        self.timezone = values.get("timezone", DTracking.TIMEZONE)
        self.zone = ZoneInfo(self.timezone)

    @property
    def endpoint(self):
        return os.environ.get("DEVLOG_ENDPOINT", f"tcp://{self.client_host}:{self.bindings['zmq'][1]}")

    @property
    def local_endpoint(self):
        host, port = self.bindings["zmq"]
        host = DNetwork.CLIENT_HOST if host == "0.0.0.0" else host
        return f"tcp://{host}:{port}"

    def database(self):
        """Resolve the K3s delivery for each new MariaDB connection."""
        if any(key in os.environ for key in ("DB_PASSWORD", "DB_SOCKET", "DEVLOG_DATABASE_ENV")):
            raise ValueError("DevLog requires a mounted DB_PASSWORD_FILE and verified cluster TLS")
        expected = {"DB_HOST": DDevLog.DATABASE_HOST, "DB_PORT": str(DDevLog.DATABASE_PORT),
                    "DB_NAME": DDevLog.NAME, "DB_USER": DDevLog.NAME}
        for key, value in expected.items():
            if os.environ.get(key, value) != value:
                raise ValueError(f"{key} does not match the DevLog cluster configuration")
        ca = Path(os.environ.get("DB_SSL_CA", ""))
        secret = Path(os.environ.get("DB_PASSWORD_FILE", ""))
        if not ca.is_absolute() or not secret.is_absolute():
            raise ValueError("DB_SSL_CA and DB_PASSWORD_FILE must be absolute paths")
        if not secret.is_file():
            raise ValueError("DB_PASSWORD_FILE must point to a mounted file")
        try:
            password = secret.read_bytes().decode("ascii").removesuffix("\n")
        except (OSError, UnicodeError):
            raise ValueError("Cannot read DB_PASSWORD_FILE") from None
        if not password.strip() or password == "CHANGE_ME" or any(c in password for c in "\r\n\0"):
            raise ValueError("Expected one password in DB_PASSWORD_FILE")
        return dict(host=DDevLog.DATABASE_HOST, port=DDevLog.DATABASE_PORT,
                    database=DDevLog.NAME, user=DDevLog.NAME, password=password,
                    ssl_ca=str(ca), connect_timeout=5, read_timeout=10, write_timeout=10)
