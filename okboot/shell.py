from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Sequence


@dataclass
class CommandResult:
    command: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


class CommandRunner:
    def __init__(self, timeout: int = 60) -> None:
        self.timeout = timeout

    def run(self, command: Sequence[str], timeout: int | None = None) -> CommandResult:
        cmd = list(command)
        try:
            completed = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout or self.timeout,
            )
            return CommandResult(cmd, completed.returncode, completed.stdout, completed.stderr)
        except FileNotFoundError as exc:
            return CommandResult(cmd, 127, "", str(exc))
        except subprocess.TimeoutExpired as exc:
            return CommandResult(cmd, 124, exc.stdout or "", exc.stderr or "command timed out")

