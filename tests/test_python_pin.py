"""Every place that pins the interpreter agrees with `[python] version` in `.devkit.toml`.

The version is written in a dozen places no updater moves, and one left behind would not
fail by itself: a workflow would test, or a release would bundle, another Python.
"""

import re
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PIN = tomllib.loads((ROOT / ".devkit.toml").read_text(encoding="utf-8"))["python"]["version"]
WORKFLOW_PIN = re.compile(r"^\s*python-version:\s*['\"]?(\d[\w.]*)", re.MULTILINE)


def test_the_suite_runs_on_the_pinned_interpreter():
    assert "{}.{}".format(*sys.version_info[:2]) == PIN


@pytest.mark.parametrize("name", ["nightly.yml", "pr-gate.yml", "release.yml"])
def test_every_workflow_job_installs_the_pin(name):
    text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
    assert set(WORKFLOW_PIN.findall(text)) == {PIN}


def test_the_setup_action_defaults_to_the_pin():
    path = ROOT / ".github" / "actions" / "setup-python-env" / "action.yml"
    assert re.findall(r'default: "([\d.]+)"', path.read_text(encoding="utf-8")) == [PIN]


def test_lint_type_check_and_floor_match_the_pin():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    ruff = tomllib.loads((ROOT / "ruff.toml").read_text(encoding="utf-8"))
    assert project["tool"]["mypy"]["python_version"] == PIN
    assert ruff["target-version"] == "py" + PIN.replace(".", "")
    # Not a floor apart: ruff formats the app into syntax only the pinned version parses.
    assert project["project"]["requires-python"] == f">={PIN}"
