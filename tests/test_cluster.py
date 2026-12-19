"""Cluster configuration, connection and schema contracts."""
from datetime import datetime
import secrets
import ssl
from unittest.mock import Mock

import pymysql
import pytest

from devlog import database
from devlog.constants.DDevLog import DDevLog
from devlog.interface.Configuration import Configuration
from devlog.interface.DbMgr import DbMgr
from devlog.interface.TaskDb import SCHEMA


@pytest.fixture
def cluster(tmp_path, monkeypatch):
    for key in DDevLog.DATABASE_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DEVLOG_DATABASE_ENV", str(tmp_path / "unused.env"))
    secret = tmp_path / "value"
    secret.write_text(secrets.token_hex(32) + "\n")
    for key, value in dict(DB_HOST="db.lab.osoyalce.com", DB_NAME="devlog", DB_USER="devlog",
                           DB_PASSWORD_FILE=str(secret), DB_SSL_CA=str(tmp_path / "ca.crt")).items():
        monkeypatch.setenv(key, value)
    return secret


def test_cluster_file_and_tls_context(cluster, monkeypatch):
    options = Configuration().database()
    assert options["password"] == cluster.read_text().strip()
    assert (options["host"], options["port"]) == ("db.lab.osoyalce.com", 3306)
    connect = Mock()
    monkeypatch.setattr(pymysql, "connect", connect)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    factory = Mock(return_value=context)
    monkeypatch.setattr(ssl, "create_default_context", factory)
    DbMgr(**options)
    factory.assert_called_once_with(cafile=options["ssl_ca"])
    args = connect.call_args.kwargs
    assert args["ssl"] is context and not args["ssl_disabled"]
    assert context.minimum_version == ssl.TLSVersion.TLSv1_3
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
    monkeypatch.setattr(pymysql, "VERSION", (1, 1, 2))
    with pytest.raises(ValueError, match="1.2.0"):
        DbMgr(**options)
    assert connect.call_count == 1


@pytest.mark.parametrize("key,value", [
    ("DB_SSL_CA", None), ("DB_SSL_CA", "ca.pem"), ("DB_SSL_CA", ""),
    ("DB_SOCKET", "/run/mysql.sock"), ("DB_PASSWORD", "ambiguous"),
    ("DB_PASSWORD_FILE", "relative"), ("DB_PASSWORD_FILE", "/no-such-devlog-secret"),
])
def test_no_ambiguous_transport_or_password(cluster, monkeypatch, key, value):
    if value is None:
        monkeypatch.delenv(key)
    else:
        monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        Configuration().database()


def test_socket_is_only_for_explicit_local_transport(cluster, monkeypatch):
    monkeypatch.delenv("DB_SSL_CA")
    for path in ("", "relative", "/run/mysql.sock"):
        monkeypatch.setenv("DB_SOCKET", path)
        with pytest.raises(ValueError):
            Configuration().database()
    monkeypatch.setenv("DB_HOST", "localhost")
    options = Configuration().database()
    assert options["unix_socket"] == "/run/mysql.sock" and options["ssl_ca"] is None


@pytest.mark.parametrize("content", [b"", b"private-line\nsecond-line", b"\xff"])
def test_bad_secret_is_rejected_without_disclosure(cluster, content):
    cluster.write_bytes(content)
    with pytest.raises(ValueError) as error:
        Configuration().database()
    assert "private-line" not in str(error.value)


def test_schema_output_needs_no_credentials(capsys, monkeypatch):
    monkeypatch.setattr(database, "DbMgr", lambda **kwargs: pytest.fail("unexpected connection"))
    database.main(["--print-schema"])
    assert capsys.readouterr().out == ";\n".join(SCHEMA) + ";\n"


@pytest.mark.database
def test_column_drift_rejected_before_any_ddl(tasks):
    tasks.db.execute("ALTER TABLE tasks MODIFY commit_message TEXT COLLATE utf8mb4_bin")
    tasks.db.execute("DROP TABLE releases")
    with pytest.raises(RuntimeError, match="tasks.commit_message"):
        tasks.initialize()
    assert not tasks.db.query("SHOW TABLES LIKE 'releases'")


@pytest.mark.database
def test_exact_git_tag_identity_with_unicode_defaults(tasks):
    for tag in ("v1.0.0-rc", "v1.0.0-RC", "v1.0.0-rc"):
        result = tasks.record_release("github.com/test/project", tag, None, "a" * 40, datetime(2026, 1, 1))
        if tag.endswith("RC"):
            assert result["inserted"]
    assert len(tasks.db.query("SELECT * FROM releases")) == 2
    tasks.check_collation()


@pytest.mark.database
def test_reviewed_upgrade_retains_history_and_case_distinct_tags(tasks):
    from conftest import ROOT

    task = tasks.start("github.com/test/project")
    tasks.complete("github.com/test/project", task["task_id"], "f" * 40, "Test 🐻")
    before = tasks.task_detail(task["task_id"])
    tasks.db.execute("""ALTER TABLE releases DROP INDEX repository_tag, DROP COLUMN tag_bytes,
                        MODIFY tag_name VARCHAR(255) COLLATE utf8mb4_bin NOT NULL,
                        ADD UNIQUE KEY repository_tag (repository_id, tag_name)""")
    tasks.db.execute("ALTER TABLE tasks MODIFY commit_sha VARCHAR(64) CHARACTER SET ascii")
    tasks.db.execute("ALTER DATABASE CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci")
    for tag in ("v1.0.0-rc", "v1.0.0-RC"):
        tasks.db.execute("""INSERT INTO releases (repository_id, tag_name, commit_sha, released_at, recorded_at)
                            SELECT repository_id, %s, commit_sha, completed_at, completed_at FROM tasks""", (tag,))
    with pytest.raises(RuntimeError, match="migration"):
        tasks.initialize()
    script = (ROOT / "deploy/container/upgrade-1.0.0.sql").read_text()
    for statement in script.split(";"):
        if statement.strip():
            tasks.db.execute(statement)
    tasks.check_collation()
    assert tasks.health()
    assert tasks.task_detail(task["task_id"]) == before
    assert {r["tag_name"] for r in tasks.db.query("SELECT tag_name FROM releases")} == {"v1.0.0-RC", "v1.0.0-rc"}
