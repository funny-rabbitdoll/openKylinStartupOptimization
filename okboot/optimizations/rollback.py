from __future__ import annotations

import json
import shutil
from pathlib import Path

from okboot.config import BACKUP_ROOT
from okboot.shell import CommandRunner


class RollbackManager:
    def __init__(self, backup_root: Path = BACKUP_ROOT, runner: CommandRunner | None = None) -> None:
        self.backup_root = backup_root
        self.runner = runner or CommandRunner()

    def rollback(self, run_id: str) -> None:
        log_path = self.backup_root / run_id / "rollback.json"
        if not log_path.exists():
            raise FileNotFoundError(f"No rollback log found for run {run_id}: {log_path}")
        log = json.loads(log_path.read_text(encoding="utf-8"))
        for proposal_record in reversed(log.get("applied", [])):
            for action_record in reversed(proposal_record.get("actions", [])):
                self._rollback_action(action_record)
        self.runner.run(["systemctl", "daemon-reload"])

    def _rollback_action(self, action_record: dict[str, object]) -> None:
        action = action_record.get("action", {})
        backup = action_record.get("backup", {})
        action_type = action.get("type")
        if action_type == "dropin":
            self._restore_file(backup)
        elif action_type == "disable_service":
            unit = action.get("unit")
            state = backup.get("state")
            if unit and state in {"enabled", "enabled-runtime", "static"}:
                self.runner.run(["systemctl", "enable", str(unit)])
            elif unit:
                self.runner.run(["systemctl", "disable", str(unit)])

    def _restore_file(self, backup: dict[str, object]) -> None:
        path = Path(str(backup.get("path")))
        if backup.get("existed") and backup.get("backup_path"):
            source = Path(str(backup["backup_path"]))
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, path)
        elif path.exists():
            path.unlink()

