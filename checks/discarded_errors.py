"""Measure for checks/commands-run-with-errors-discarded.toml: does the built executable still
run a command when PowerShell throws its error output away?

    python checks/discarded_errors.py <checkout> <work>

PowerShell does not wait for a windowed program, so the pipe behind `2>$null` has no reader
by the time the program writes to it. Uses the build `built_exe_plan.py` keeps. `plan` and
`status` only read, and `LOCALAPPDATA` points into `<work>`. Prints `name = value` lines:

- `crashed`: PowerShell launches still there after `WAIT_SECONDS`, which is how the crash
  dialog shows; each is then stopped;
- `finished`: PowerShell launches that wrote their log, so got past their start, and ended;
- `exit_code`, `plan_lines`: `plan retro` with a dead error pipe and its list in a file.

Stdlib only: `acceptance.py` runs it with the machine's Python.
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from built_exe_plan import PLAN, built_clone, plain_environment

COMMANDS = ["status", "plan retro"]
REDIRECTIONS = ["2>$null", "*> $null", "2>&1"]
WAIT_SECONDS = 15


def quoted(exe: Path) -> str:
    """The path as a PowerShell literal."""
    return "'" + str(exe).replace("'", "''") + "'"


def running_ids(exe: Path) -> set[int]:
    script = f"(Get-Process Skinamp -ErrorAction Ignore | Where-Object Path -eq {quoted(exe)}).Id"
    result = subprocess.run(
        ["pwsh", "-NoProfile", "-Command", f"{script}; exit 0"],
        capture_output=True,
        text=True,
        check=True,
    )
    return {int(word) for word in result.stdout.split()}


def stop_stuck(exe: Path, before: set[int]) -> int:
    """Give this check's launches time to end, stop those that did not, and count them."""
    if ids := running_ids(exe) - before:
        listed = ",".join(map(str, ids))
        wait = f"Wait-Process -Id {listed} -Timeout {WAIT_SECONDS} -ErrorAction Ignore; exit 0"
        subprocess.run(["pwsh", "-NoProfile", "-Command", wait], check=True)
    stuck = running_ids(exe) - before
    for pid in stuck:
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, check=False)
    return len(stuck)


def powershell_launches(exe: Path, work: Path) -> tuple[int, int]:
    """(crashed, finished) over every command and redirection, all started together."""
    before = running_ids(exe)
    shells, logs = [], []
    for command in COMMANDS:
        for number, redirection in enumerate(REDIRECTIONS):
            data = work / f"{command.split()[0]}-{number}"
            data.mkdir(parents=True, exist_ok=True)
            log = data / "SkinampData" / "state" / "skinamp.log"
            log.unlink(missing_ok=True)
            logs.append(log)
            shell = subprocess.Popen(
                ["pwsh", "-NoProfile", "-Command", f"& {quoted(exe)} {command} {redirection}"],
                env=plain_environment(os.environ, data),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            shells.append(shell)
    for shell in shells:
        shell.wait()
    crashed = stop_stuck(exe, before)
    return crashed, max(0, sum(log.exists() for log in logs) - crashed)


def plan_with_dead_errors(exe: Path, work: Path) -> tuple[int, int]:
    """(exit code, lines listed) when nobody reads the errors any more."""
    reader, writer = os.pipe()
    os.close(reader)
    listing = work / "plan.txt"
    try:
        with listing.open("wb") as out:
            env = plain_environment(os.environ, work)
            process = subprocess.Popen([str(exe), *PLAN], env=env, stdout=out, stderr=writer)
            try:
                code = process.wait(timeout=WAIT_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
                code = process.wait() or 1
    finally:
        os.close(writer)
    return code, len(listing.read_bytes().splitlines())


def main(checkout: Path, work: Path) -> int:
    exe = built_clone(checkout) / "dist" / "Skinamp" / "Skinamp.exe"
    crashed, finished = powershell_launches(exe, work)
    code, lines = plan_with_dead_errors(exe, work)
    print(f"crashed = {crashed}")
    print(f"finished = {finished}")
    print(f"exit_code = {code}")
    print(f"plan_lines = {lines}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
