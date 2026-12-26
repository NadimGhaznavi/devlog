from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from zoneinfo import ZoneInfo

import pytest

from devlog.activity.Report import Report
from devlog.activity.TaskHistory import TaskHistory
from devlog.entity.TrackingError import TrackingError
from devlog.interface.DbMgr import DbMgr
from devlog.interface.TaskDb import TaskDb


pytestmark = pytest.mark.database
A, B = "github.com/example/a", "github.com/example/b"


def test_status_is_global_and_read_only(tasks):
    t = lambda hour: datetime(2026, 10, 24, hour)

    def status(task_id, repository, seconds, now, paused=()):
        before = {table: tasks.db.query(f"SELECT * FROM {table}")
                  for table in ("repositories", "tasks", "intervals", "tracker_state")}
        assert tasks.status(now=now) == {"task_id": task_id, "repository": repository,
                                         "active_seconds": seconds,
                                         "paused_tasks": [{"task_id": task, "repository": repo}
                                                          for task, repo in paused]}
        assert {table: tasks.db.query(f"SELECT * FROM {table}") for table in before} == before

    status(None, None, 0, t(10))
    first = tasks.start(B, now=t(10))["task_id"]
    status(first, B, 3600, t(11))
    second = tasks.start(A, now=t(12))["task_id"]
    status(second, A, 3600, t(13), [(first, B)])
    tasks.pause(A, now=t(14))
    status(None, None, 0, t(15), [(second, A), (first, B)])
    tasks.start(B, now=t(16))
    status(first, B, 10800, t(17), [(second, A)])
    tasks.complete(B, first, "a" * 40, "done", now=t(18))
    status(None, None, 0, t(19), [(second, A)])
    tasks.complete(A, second, "b" * 40, "done", now=t(20))
    status(None, None, 0, t(21))


def test_status_sums_subsecond_intervals_before_formatting(tasks):
    start = datetime(2026, 10, 24, 10)
    tasks.start(A, now=start)
    tasks.pause(A, now=start + timedelta(seconds=30.5))
    tasks.start(A, now=start + timedelta(hours=1))
    result = tasks.status(now=start + timedelta(hours=1, seconds=29.6))
    assert result["active_seconds"] == pytest.approx(60.1)


@pytest.mark.parametrize("microseconds", [59_999_999, 60_000_000, 300_000_000])
def test_history_and_daily_totals_preserve_minute_boundaries(tasks, microseconds):
    start = datetime(2026, 10, 24, 10)
    end = start + timedelta(microseconds=microseconds)
    tasks.start(A, now=start)
    tasks.close(A, "Checked task duration", now=end)
    history = TaskHistory(tasks, ZoneInfo("UTC"))
    daily = history.daily(day="2026-10-24")
    project = history.project(repository=A)
    for view in (daily, project):
        assert round(view["tasks"][0]["hours"] * 3_600_000_000) == microseconds
        assert round(view["total_hours"] * 3_600_000_000) == microseconds


def test_pause_reports_persisted_timestamp_only_when_running(tasks):
    start = datetime(2026, 10, 24, 10)
    stop = start + timedelta(hours=2, microseconds=123456)
    task = tasks.start(A, now=start)
    result = tasks.pause(A, now=stop)
    assert result == {"task_id": task["task_id"], "status": "paused",
                      "paused_at": "2026-10-24T12:00:00.123456+00:00"}
    before = tasks.task_detail(task["task_id"])
    assert before["intervals"][0]["ended_at"] == stop
    assert tasks.pause(A, now=stop + timedelta(hours=1))["paused_at"] is None
    assert tasks.task_detail(task["task_id"]) == before


def test_switch_resume_pause_commit_and_new_task(tasks):
    t = lambda hour: datetime(2026, 10, 24, hour)
    first = tasks.start(A, now=t(10))["task_id"]
    assert tasks.start(A, now=t(10))["task_id"] == first
    second = tasks.start(B, now=t(11))["task_id"]
    tasks.pause(B, now=t(12))
    assert tasks.start(A, now=t(13))["task_id"] == first
    tasks.pause(B, now=t(13))  # Pausing B must leave A running.
    tasks.complete(A, first, "a" * 40, "完成 ' %s", now=t(14))
    tasks.complete(A, first, "a" * 40, "duplicate ignored", now=t(15))
    assert tasks.db.query("SELECT COUNT(*) AS n FROM intervals WHERE ended_at IS NULL")[0]["n"] == 0
    rows = tasks.db.query("SELECT task_id, status, commit_message FROM tasks ORDER BY task_id")
    assert rows == [dict(task_id=first, status="completed", commit_message="完成 ' %s"),
                    dict(task_id=second, status="paused", commit_message=None)]
    report = Report(tasks, ZoneInfo("UTC")).read(start="2026-10-24", end="2026-10-24", now=t(15).replace(tzinfo=timezone.utc))
    assert report["total_hours"] == 3
    assert report["days"] == [dict(date="2026-10-24", hours=3, projects={A: 2, B: 1},
                                   task_hours={A: [2], B: [1]})]
    report = Report(tasks, ZoneInfo("UTC")).read(repository=A, start="2026-10-24", end="2026-10-24", now=t(15).replace(tzinfo=timezone.utc))
    assert report["total_hours"] == 2
    assert report["days"] == [dict(date="2026-10-24", hours=2, projects={A: 2}, task_hours={A: [2]})]
    assert tasks.start(A, now=t(16))["task_id"] != first
    report = Report(tasks, ZoneInfo("UTC")).read(
        repository=A, start="2026-10-24", end="2026-10-24", now=t(19).replace(tzinfo=timezone.utc))
    assert report["days"] == [dict(date="2026-10-24", hours=5, projects={A: 5}, task_hours={A: [2, 3]})]


def test_switch_failure_rolls_back_previous_pause(tasks, monkeypatch):
    first = tasks.start(A)["task_id"]
    insert = tasks.db.insert

    def fail_new_interval(sql, params=()):
        if "INSERT INTO intervals" in sql:
            raise RuntimeError("injected write failure")
        return insert(sql, params)

    monkeypatch.setattr(tasks.db, "insert", fail_new_interval)
    with pytest.raises(RuntimeError, match="injected"):
        tasks.start(B)
    assert tasks.db.query("SELECT active_task_id FROM tracker_state")[0]["active_task_id"] == first
    assert tasks.db.query("SELECT status FROM tasks WHERE task_id = %s", (first,))[0]["status"] == "running"
    assert tasks.db.query("SELECT COUNT(*) AS n FROM intervals WHERE ended_at IS NULL")[0]["n"] == 1
    assert tasks.repositories() == [A]


@pytest.mark.parametrize("state", ["running", "paused", "other_running"])
def test_close_preserves_only_active_time_without_a_commit(tasks, state):
    def t(hour):
        return datetime(2026, 10, 24, hour)

    task_id = tasks.start(A, now=t(8))["task_id"]
    tasks.pause(A, now=t(9))
    tasks.start(A, now=t(10))
    if state == "paused":
        tasks.pause(A, now=t(11))
    elif state == "other_running":
        other_id = tasks.start(B, now=t(11))["task_id"]
        other = tasks.task_detail(other_id)

    description = f"Reviewed {state} timing"
    assert tasks.close(A, description, now=t(12)) == {"task_id": task_id, "status": "completed", "commit_sha": None}
    task = tasks.task_detail(task_id)
    assert task["completed_at"] == t(12)
    assert task["commit_sha"] is None and task["commit_message"] == description
    end = t(12) if state == "running" else t(11)
    assert [(i["started_at"], i["ended_at"]) for i in task["intervals"]] == [(t(8), t(9)), (t(10), end)]
    report = Report(tasks, ZoneInfo("UTC")).read(
        repository=A, start="2026-10-24", end="2026-10-24", now=t(13).replace(tzinfo=timezone.utc))
    assert report["total_hours"] == (3 if state == "running" else 2)
    status = tasks.status(now=t(13))
    assert not status["paused_tasks"]
    if state == "other_running":
        assert status["task_id"] == other_id and tasks.task_detail(other_id) == other
    else:
        assert status["task_id"] is None
    with pytest.raises(TrackingError, match="no_task"):
        tasks.close(A, "Retry", now=t(13))
    with pytest.raises(TrackingError, match="task_conflict"):
        tasks.complete(A, task_id, "c" * 40, "stale preflight", now=t(13))
    assert tasks.start(A, now=t(14))["task_id"] != task_id
    tasks.close(A, "Second review", now=t(15))
    assert tasks.task_detail(task_id) == task


def test_close_rolls_back_stop_if_completion_fails(tasks, monkeypatch):
    task_id = tasks.start(A)["task_id"]
    before = tasks.task_detail(task_id)
    execute = tasks.db.execute

    def fail_completion(sql, params=()):
        if "completed_at =" in sql:
            raise RuntimeError("injected completion failure")
        return execute(sql, params)

    monkeypatch.setattr(tasks.db, "execute", fail_completion)
    with pytest.raises(RuntimeError, match="injected completion failure"):
        tasks.close(A, "Review")
    assert tasks.status()["task_id"] == task_id
    assert tasks.task_detail(task_id) == before


@pytest.mark.parametrize("state", ["running", "paused", "other_running"])
def test_cancel_deletes_only_unfinished_task_and_all_its_intervals(tasks, state):
    t = lambda hour: datetime(2026, 10, 24, hour)
    completed_id = tasks.start(A, now=t(8))["task_id"]
    tasks.complete(A, completed_id, "a" * 40, "Keep this commit", now=t(9))
    completed = tasks.task_detail(completed_id)
    tasks.record_release(A, "v1.0.0", None, "a" * 40, t(9))
    releases = tasks.db.query("SELECT * FROM releases")
    task_id = tasks.start(A, now=t(10))["task_id"]
    tasks.pause(A, now=t(11))
    tasks.start(A, now=t(12))
    if state == "paused":
        tasks.pause(A, now=t(13))
    elif state == "other_running":
        other_id = tasks.start(B, now=t(13))["task_id"]
        other = tasks.task_detail(other_id)

    assert tasks.cancel(A) == {"task_id": task_id}
    assert tasks.db.query("SELECT * FROM tasks WHERE task_id = %s", (task_id,)) == []
    assert tasks.db.query("SELECT * FROM intervals WHERE task_id = %s", (task_id,)) == []
    assert tasks.task_detail(completed_id) == completed
    assert tasks.db.query("SELECT * FROM releases") == releases
    assert [task["task_id"] for task in tasks.project_history(A, t(14))["tasks"]] == [completed_id]
    assert A in tasks.repositories()
    status = tasks.status(now=t(14))
    assert status["paused_tasks"] == []
    if state == "other_running":
        assert status["task_id"] == other_id
        assert status["active_seconds"] == 3600
        assert tasks.task_detail(other_id) == other
    else:
        assert status["task_id"] is None
    report = Report(tasks, ZoneInfo("UTC")).read(
        repository=A, start="2026-10-24", end="2026-10-24", now=t(14).replace(tzinfo=timezone.utc))
    assert report["total_hours"] == 1
    with pytest.raises(TrackingError, match="no_task"):
        tasks.cancel(A)
    assert tasks.start(A, now=t(15))["task_id"] != task_id


@pytest.mark.parametrize("completed", [False, True])
def test_cancel_without_unfinished_task_changes_nothing(tasks, completed):
    if completed:
        task_id = tasks.start(A)["task_id"]
        tasks.complete(A, task_id, "a" * 40, "Keep this commit")
    tasks.start(B)
    before = {table: tasks.db.query(f"SELECT * FROM {table}")
              for table in ("repositories", "tasks", "intervals", "tracker_state")}
    with pytest.raises(TrackingError, match="no_task"):
        tasks.cancel(A)
    assert {table: tasks.db.query(f"SELECT * FROM {table}") for table in before} == before


@pytest.mark.parametrize("paused", [False, True])
def test_cancel_failure_rolls_back_task_intervals_and_tracker(tasks, monkeypatch, paused):
    tasks.start(A)
    if paused:
        tasks.start(B)
    before = {table: tasks.db.query(f"SELECT * FROM {table}")
              for table in ("repositories", "tasks", "intervals", "tracker_state")}
    execute = tasks.db.execute

    def fail_task_deletion(sql, params=()):
        if "DELETE FROM tasks" in sql:
            raise RuntimeError("injected delete failure")
        return execute(sql, params)

    monkeypatch.setattr(tasks.db, "execute", fail_task_deletion)
    with pytest.raises(RuntimeError, match="injected delete failure"):
        tasks.cancel(A)
    assert {table: tasks.db.query(f"SELECT * FROM {table}") for table in before} == before


def test_concurrent_starts_leave_one_active_task(db_options):
    barrier = Barrier(2)

    def start(repository):
        with DbMgr(**db_options) as db:
            barrier.wait(timeout=5)
            return TaskDb(db).start(repository)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(start, name) for name in (A, B)]
        for future in futures:
            future.result(timeout=10)
    with DbMgr(**db_options) as db:
        assert db.query("SELECT COUNT(*) AS n FROM intervals WHERE ended_at IS NULL")[0]["n"] == 1
        assert db.query("SELECT COUNT(*) AS n FROM tasks WHERE status = 'running'")[0]["n"] == 1


@pytest.mark.parametrize("day,start,end,hours", [
    ("2026-03-08", datetime(2026, 3, 8, 5), datetime(2026, 3, 9, 4), 23),
    ("2026-11-01", datetime(2026, 11, 1, 4), datetime(2026, 11, 2, 5), 25),
])
def test_local_days_include_dst(tasks, day, start, end, hours):
    task = tasks.start(A, now=start)
    tasks.complete(A, task["task_id"], "b" * 40, "DST", now=end)
    report = Report(tasks, ZoneInfo("America/Toronto")).read(start=day, end=day, now=end.replace(tzinfo=timezone.utc))
    assert report["total_hours"] == hours
    assert report["days"][0]["projects"] == {A: hours}
    assert report["days"][0]["task_hours"] == {A: [hours]}


def test_midnight_splits_and_open_intervals_survive_new_connection(tasks, db_options):
    tasks.start(A, now=datetime(2026, 10, 24, 3, 30))
    with DbMgr(**db_options) as db:
        report = Report(TaskDb(db), ZoneInfo("America/Toronto")).read(
            start="2026-10-23", end="2026-10-24", now=datetime(2026, 10, 24, 5, tzinfo=timezone.utc))
    assert [day["hours"] for day in report["days"]] == [.5, 1]
    assert [day["projects"] for day in report["days"]] == [{A: .5}, {A: 1}]
    assert [day["task_hours"] for day in report["days"]] == [{A: [.5]}, {A: [1]}]


def test_project_stacks_across_midnight_and_empty_days(tasks):
    tasks.start(A, now=datetime(2026, 10, 24, 23))
    tasks.start(B, now=datetime(2026, 10, 25, 1))
    report = Report(tasks, ZoneInfo("UTC")).read(
        start="2026-10-23", end="2026-10-26", now=datetime(2026, 10, 25, 3, tzinfo=timezone.utc))
    assert report["days"] == [
        dict(date="2026-10-23", hours=0, projects={}, task_hours={}),
        dict(date="2026-10-24", hours=1, projects={A: 1}, task_hours={A: [1]}),
        dict(date="2026-10-25", hours=3, projects={A: 1, B: 2}, task_hours={A: [1], B: [2]}),
        dict(date="2026-10-26", hours=0, projects={}, task_hours={}),
    ]
    assert report["total_hours"] == 4


def test_reject_missing_task_and_conflicting_completion(tasks):
    with pytest.raises(TrackingError, match="no_task"):
        tasks.prepare_commit(A)
    task = tasks.start(A)["task_id"]
    tasks.complete(A, task, "c" * 40, "done")
    assert tasks.prepare_commit(A, commit_sha="c" * 40)["status"] == "completed"
    with pytest.raises(TrackingError, match="task_conflict"):
        tasks.complete(A, task, "d" * 40, "wrong")


def test_manager_transaction_rollback_and_parameters(tasks):
    before = tasks.db.query("SELECT COUNT(*) AS n FROM repositories")[0]["n"]
    with pytest.raises(RuntimeError):
        with tasks.db.transaction():
            tasks.db.insert("INSERT INTO repositories (identity) VALUES (%s)", ("Unicode 完成 ' OR 1=1",))
            raise RuntimeError("rollback")
    assert tasks.db.query("SELECT COUNT(*) AS n FROM repositories")[0]["n"] == before


def overnight_task(tasks):
    task_id = tasks.start(A, now=datetime(2026, 10, 25, 1))["task_id"]  # 21:00 Toronto
    tasks.complete(A, task_id, "e" * 40, "Overnight task", now=datetime(2026, 10, 25, 13))
    interval_id = tasks.task_detail(task_id)["intervals"][0]["interval_id"]
    return task_id, interval_id


def test_insert_overnight_pause_recalculates_days_and_preserves_commit(tasks):
    task_id, interval_id = overnight_task(tasks)
    before = tasks.task_detail(task_id)
    history = TaskHistory(tasks, ZoneInfo("America/Toronto"))
    history.insert_pause(task_id, dict(interval_id=str(interval_id), pause_start="2026-10-24T22:00",
                                       pause_end="2026-10-25T08:00"))
    report = Report(tasks, history.zone).read(start="2026-10-24", end="2026-10-25")
    assert [day["hours"] for day in report["days"]] == [1, 1]
    assert [day["task_hours"] for day in report["days"]] == [{A: [1]}, {A: [1]}]
    assert report["total_hours"] == 2
    detail = tasks.task_detail(task_id)
    assert {k: v for k, v in detail.items() if k != "intervals"} == {
        k: v for k, v in before.items() if k != "intervals"}
    timeline = history.read(task_id)["timeline"]
    assert len(timeline) == 3
    assert timeline[1] == dict(interval_id=None, started_at="2026-10-24 22:00:00",
                               ended_at="2026-10-25 08:00:00", elapsed_time="10:00:00")
    assert [task["task_id"] for task in history.list(day="2026-10-25")["tasks"]] == [task_id]
    assert history.list(day="2026-10-25")["tasks"][0]["hours"] == 1
    other = tasks.start(B, now=datetime(2026, 10, 25, 14))["task_id"]
    tasks.pause(B, now=datetime(2026, 10, 25, 15))
    filtered = history.list(day="2026-10-25", repository=B)["tasks"]
    assert [(task["task_id"], task["hours"]) for task in filtered] == [(other, 1)]
    with pytest.raises(TrackingError, match="pause_conflict"):
        history.insert_pause(task_id, dict(interval_id=str(interval_id), pause_start="2026-10-24T22:00",
                                           pause_end="2026-10-25T08:00"))


@pytest.mark.parametrize("start,end,expected", [
    (datetime(2026, 10, 25, 2), None, [(datetime(2026, 10, 25, 1), datetime(2026, 10, 25, 2))]),
    (datetime(2026, 10, 25, 1), datetime(2026, 10, 25, 12),
     [(datetime(2026, 10, 25, 12), datetime(2026, 10, 25, 13))]),
    (datetime(2026, 10, 25, 1), None, []),
])
def test_pause_can_trim_either_edge_or_exclude_the_whole_interval(tasks, start, end, expected):
    task_id, interval_id = overnight_task(tasks)
    tasks.insert_pause(task_id, interval_id, start, end)
    assert [(i["started_at"], i["ended_at"]) for i in tasks.task_detail(task_id)["intervals"]] == expected
    # Even a task with all active time removed remains discoverable.
    assert TaskHistory(tasks, ZoneInfo("UTC")).list(day="2026-10-25")["tasks"][0]["task_id"] == task_id


@pytest.mark.parametrize("start,end", [
    (datetime(2026, 10, 25, 0), datetime(2026, 10, 25, 2)),
    (datetime(2026, 10, 25, 2), datetime(2026, 10, 25, 14)),
    (datetime(2026, 10, 25, 3), datetime(2026, 10, 25, 2)),
    (datetime(2026, 10, 25, 2), datetime(2026, 10, 25, 2)),
])
def test_invalid_pause_leaves_intervals_unchanged(tasks, start, end):
    task_id, interval_id = overnight_task(tasks)
    before = tasks.task_detail(task_id)
    with pytest.raises(TrackingError, match="bad_pause"):
        tasks.insert_pause(task_id, interval_id, start, end)
    assert tasks.task_detail(task_id) == before


def test_pause_replacement_rolls_back_on_failure(tasks, monkeypatch):
    task_id, interval_id = overnight_task(tasks)
    before = tasks.task_detail(task_id)
    insert = tasks.db.insert
    writes = []

    def fail_second_interval(sql, params=()):
        writes.append(params)
        if len(writes) == 2:
            raise RuntimeError("injected interval failure")
        return insert(sql, params)

    monkeypatch.setattr(tasks.db, "insert", fail_second_interval)
    with pytest.raises(RuntimeError, match="injected"):
        tasks.insert_pause(task_id, interval_id, datetime(2026, 10, 25, 2), datetime(2026, 10, 25, 12))
    assert tasks.task_detail(task_id) == before


def test_corrections_leave_active_timer_intact_and_reject_open_or_wrong_task_intervals(tasks):
    old, old_interval = overnight_task(tasks)
    active = tasks.start(B, now=datetime(2026, 10, 25, 14))["task_id"]
    open_interval = tasks.task_detail(active)["intervals"][0]["interval_id"]
    for task_id, interval_id in ((active, open_interval), (active, old_interval)):
        with pytest.raises(TrackingError, match="pause_conflict"):
            tasks.insert_pause(task_id, interval_id, datetime(2026, 10, 25, 15), None)
    tasks.insert_pause(old, old_interval, datetime(2026, 10, 25, 2), None)
    assert tasks.db.query("SELECT active_task_id FROM tracker_state")[0]["active_task_id"] == active
    assert tasks.task_detail(active)["intervals"][0]["ended_at"] is None


def test_task_drilldown_uses_local_midnight_as_an_exclusive_end(tasks):
    task_id = tasks.start(A, now=datetime(2026, 10, 24, 23))["task_id"]
    tasks.complete(A, task_id, "f" * 40, "Before midnight", now=datetime(2026, 10, 25, 4))
    history = TaskHistory(tasks, ZoneInfo("America/Toronto"))
    assert history.list(day="2026-10-24")["tasks"][0]["hours"] == 5
    assert history.list(day="2026-10-25")["tasks"] == []
