"""The pure parts of `checks/discarded_errors.py`; the check itself runs on the real desktop."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "checks" / "discarded_errors.py"
spec = importlib.util.spec_from_file_location("discarded_errors", SCRIPT)
assert spec is not None and spec.loader is not None
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def test_a_path_is_quoted_for_powershell():
    assert check.quoted(Path("it's.exe")) == "'it''s.exe'"


def test_only_this_checks_own_launches_are_stopped_and_counted(monkeypatch):
    calls = []
    monkeypatch.setattr(check, "running_ids", lambda _exe: {1, 2})
    monkeypatch.setattr(check.subprocess, "run", lambda command, **_: calls.append(command))
    assert check.stop_stuck(Path("Skinamp.exe"), before={1}) == 1
    assert [c for c in calls if c[0] == "taskkill"] == [["taskkill", "/F", "/PID", "2"]]


def test_nothing_is_stopped_when_every_launch_ended(monkeypatch):
    calls = []
    monkeypatch.setattr(check, "running_ids", lambda _exe: {1})
    monkeypatch.setattr(check.subprocess, "run", lambda command, **_: calls.append(command))
    assert check.stop_stuck(Path("Skinamp.exe"), before={1}) == 0
    assert calls == []
