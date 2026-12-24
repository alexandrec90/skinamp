"""The pure parts of `checks/built_exe_plan.py`; the check itself runs on the real desktop."""

import importlib.util
import shutil
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "checks" / "built_exe_plan.py"
spec = importlib.util.spec_from_file_location("built_exe_plan", SCRIPT)
assert spec is not None and spec.loader is not None
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def test_the_executable_runs_without_the_checks_forced_encoding(tmp_path):
    forced = {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PATH": "p", "LOCALAPPDATA": "own"}
    assert check.plain_environment(forced, tmp_path) == {"PATH": "p", "LOCALAPPDATA": str(tmp_path)}


def test_an_old_build_with_read_only_files_is_removed(tmp_path):
    old = tmp_path / "old"
    old.mkdir()
    (old / "object").write_text("x", encoding="utf-8")
    (old / "object").chmod(0o400)
    shutil.rmtree(old, onexc=check.remove_read_only)
    assert not old.exists()


def test_an_error_message_is_not_a_change():
    components = check.components_of(b"colors     Set X\n\nicons      icon of A.lnk\n")
    assert components == {"colors", "icons"}
    stopped = b"colors     Set X\n\n'charmap' codec can't encode\n"
    assert check.change_lines(stopped, components) == 1


def test_a_name_in_the_ansi_code_page_still_counts():
    assert check.change_lines(b"icons      icon of Fran\xe7ais.lnk\r\n", {"icons"}) == 1
