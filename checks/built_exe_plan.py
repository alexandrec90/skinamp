"""Measure for checks/built-exe-plans-this-desktop.toml: does the built executable list every
change `plan retro` finds on this real desktop?

    python checks/built_exe_plan.py <checkout> <work>

Builds the checkout's HEAD in a clone under the temp folder, kept until HEAD moves, so
nothing is written to the checkout. `plan` is read-only, and `LOCALAPPDATA` points into
`<work>`, so the user's own `SkinampData` is never touched. Prints `name = value` lines:

- `exit_code`: what the executable's `plan retro` exited with, its output redirected;
- `plan_lines`: the changes it listed;
- `missing_lines`: how many of the changes the source lists in UTF-8 it did not;
- `bundles_pinned_python`: 1 when the build holds the interpreter `.devkit.toml` pins.

Stdlib only: `acceptance.py` runs it with the machine's Python.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path

CACHE = Path(tempfile.gettempdir()) / "skinamp-built-exe-check"
PLAN = ["plan", "retro"]


def plain_environment(env: Mapping[str, str], data: Path) -> dict[str, str]:
    """`env` as a user's terminal has it: no forced encoding, and `data` for app data."""
    kept = {k: v for k, v in env.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    return {**kept, "LOCALAPPDATA": str(data)}


def change_lines(output: bytes, components: set[str]) -> int:
    """How many lines of `plan`'s output are changes, not an error message."""
    lines = output.decode("utf-8", errors="replace").splitlines()
    return sum(1 for line in lines if line.split(maxsplit=1)[:1] and line.split()[0] in components)


def components_of(output: bytes) -> set[str]:
    lines = output.decode("utf-8").splitlines()
    return {line.split(maxsplit=1)[0] for line in lines if line.strip()}


def remove_read_only(call: Callable[[str], object], path: str, _error: BaseException) -> None:
    """Retry what `rmtree` failed at: Windows will not delete git's read-only objects."""
    os.chmod(path, 0o700)
    call(path)


def built_clone(checkout: Path) -> Path:
    """A clone of the checkout's HEAD with its executable built, reused for that commit."""
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=checkout, capture_output=True, text=True, check=True
    ).stdout.strip()
    clone = CACHE / head[:12]
    if (clone / "dist" / "Skinamp" / "Skinamp.exe").exists():
        return clone
    if CACHE.exists():
        shutil.rmtree(CACHE, onexc=remove_read_only)
    CACHE.mkdir()
    subprocess.run(["git", "clone", "--quiet", str(checkout), str(clone)], check=True)
    subprocess.run(["git", "checkout", "--quiet", "--detach", head], cwd=clone, check=True)
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    build = ["uv", "run", "--quiet", "--extra", "dev", "python", "scripts/build-release.py"]
    subprocess.run(build, cwd=clone, env=env, check=True)
    return clone


def main(checkout: Path, work: Path) -> int:
    clone = built_clone(checkout)
    app = clone / "dist" / "Skinamp"
    env = plain_environment(os.environ, work)
    source = subprocess.run(
        [str(clone / ".venv" / "Scripts" / "python.exe"), "-m", "skinamp", *PLAN],
        cwd=clone,
        env={**env, "PYTHONUTF8": "1"},
        capture_output=True,
        check=True,
    )
    built = subprocess.run(
        [str(app / "Skinamp.exe"), *PLAN], cwd=work, env=env, capture_output=True, check=False
    )
    components = components_of(source.stdout)
    listed = change_lines(built.stdout, components)
    pin = tomllib.loads((clone / ".devkit.toml").read_text(encoding="utf-8"))["python"]["version"]
    dll = app / "_internal" / f"python{pin.replace('.', '')}.dll"
    print(f"exit_code = {built.returncode}")
    print(f"plan_lines = {listed}")
    print(f"missing_lines = {change_lines(source.stdout, components) - listed}")
    print(f"bundles_pinned_python = {int(dll.exists())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
