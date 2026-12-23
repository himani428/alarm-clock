from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from typer.testing import CliRunner

from alarm_clock import cli
from alarm_clock.core import Alarm, AlarmError, Store, next_occurrence, parse_days, parse_time

NOW = datetime(2026, 12, 22, 23, 59, tzinfo=UTC)  # Tuesday


def test_parsing():
    assert parse_time("12am") == "00:00"
    assert parse_time("7:30 PM") == "19:30"
    assert parse_days("fri,mon,mon") == [0, 4]
    for bad in ("24:00", "7", "13pm", "07:60"):
        with pytest.raises(AlarmError):
            parse_time(bad)
    with pytest.raises(AlarmError):
        parse_days("funday")


def test_midnight_and_weekday():
    assert next_occurrence("00:00", [], NOW, UTC) == NOW + timedelta(minutes=1)
    assert next_occurrence("07:00", [0], NOW, UTC).day == 28


def test_dst_gap_and_overlap():
    zone = ZoneInfo("America/New_York")
    gap = next_occurrence("02:30", [], datetime(2026, 3, 8, 5, tzinfo=UTC), zone)
    assert gap == datetime(2026, 3, 8, 7, 30, tzinfo=UTC)
    first = next_occurrence("01:30", [], datetime(2026, 11, 1, 4, tzinfo=UTC), zone)
    assert next_occurrence("01:30", [], first, zone).day == 2


def test_snooze_then_dismiss():
    alarm = Alarm(1, "23:59", days=[1], next_at=NOW)
    alarm.resolve(NOW, 5, UTC)
    assert alarm.due_at() == NOW + timedelta(minutes=5)
    assert alarm.next_at == NOW + timedelta(days=7)
    alarm.resolve(NOW + timedelta(minutes=5), 0, UTC)
    assert alarm.due_at() == NOW + timedelta(days=7)


def test_persistence_and_corruption(tmp_path):
    store = Store(tmp_path / "a.json")
    with store.edit() as alarms:
        alarms.append(Alarm(1, "07:00", next_at=NOW))
    assert store.load()[0].next_at == NOW
    assert list(tmp_path.iterdir()) == [store.path]
    store.path.write_text("{broken")
    with pytest.raises(AlarmError), store.edit():
        pass
    assert store.path.read_text() == "{broken"


def test_trigger_once_and_missed(tmp_path, monkeypatch):
    monkeypatch.setenv("ALARM_HOME", str(tmp_path))
    monkeypatch.setattr(cli, "now", lambda: NOW)
    rings = []
    monkeypatch.setattr(cli, "ask", lambda alarm, minutes: rings.append(alarm.id) or 0)
    with cli.store().edit() as alarms:
        alarms.append(Alarm(1, "23:59", next_at=NOW))
        alarms.append(Alarm(2, "01:00", next_at=NOW - timedelta(hours=1)))
    cli.tick(5)
    cli.tick(5)
    assert rings == [1]
    assert not any(a.enabled for a in cli.store().load())


def test_cli(tmp_path, monkeypatch):
    monkeypatch.setenv("ALARM_HOME", str(tmp_path))
    run = CliRunner().invoke
    for args in (
        ["set", "7pm"],
        ["disable", "1"],
        ["enable", "1"],
        ["edit", "1", "--time", "8:00"],
    ):
        assert run(cli.app, args).exit_code == 0
    assert cli.store().load()[0].at == "08:00"
    assert run(cli.app, ["delete", "1"], input="n\n").exit_code == 1
    assert run(cli.app, ["delete", "1", "--yes"]).exit_code == 0
    assert cli.store().load() == []
