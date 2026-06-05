from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from okboot.config import BACKUP_ROOT
from okboot.models import Action, OptimizationProposal, RiskLevel, to_plain
from okboot.shell import CommandRunner


class OptimizationApplier:
    def __init__(self, backup_root: Path = BACKUP_ROOT, runner: CommandRunner | None = None) -> None:
        self.backup_root = backup_root
        self.runner = runner or CommandRunner()

    def apply(self, run_id: str, proposals: list[OptimizationProposal], include_risky: bool = False, assume_yes: bool = False) -> Path:
        backup_dir = self.backup_root / run_id
        backup_dir.mkdir(parents=True, exist_ok=True)
        log: dict[str, object] = {
            "run_id": run_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "applied": [],
        }

        for proposal in proposals:
            if proposal.risk == RiskLevel.RISKY and not include_risky:
                continue
            if not assume_yes and not self._confirm(proposal):
                continue
            self._apply_proposal(proposal, backup_dir, log)

        log_path = backup_dir / "rollback.json"
        log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
        self.runner.run(["systemctl", "daemon-reload"])
        return log_path

    def _confirm(self, proposal: OptimizationProposal) -> bool:
        print()
        print(f"[{proposal.risk.value}] {proposal.title}")
        print(f"Unit: {proposal.unit}")
        print(f"Expected saving: {proposal.expected_saving_ms:.0f} ms")
        for item in proposal.evidence[:3]:
            print(f"Evidence: {item}")
        answer = input("Apply this optimization? [y/N] ").strip().lower()
        return answer in {"y", "yes"}

    def _apply_proposal(self, proposal: OptimizationProposal, backup_dir: Path, log: dict[str, object]) -> None:
        applied_actions: list[dict[str, object]] = []
        for action in proposal.apply_actions:
            backup_info = self._backup(action, backup_dir)
            self._apply_action(action)
            applied_actions.append({"action": to_plain(action), "backup": backup_info})
        log["applied"].append({"proposal": to_plain(proposal), "actions": applied_actions})

    def _backup(self, action: Action, backup_dir: Path) -> dict[str, object]:
        if action.type == "dropin" and action.path:
            path = Path(action.path)
            backup = {"type": "file", "path": str(path), "existed": path.exists()}
            if path.exists():
                backup_path = backup_dir / "files" / path.relative_to(path.anchor).as_posix()
                backup_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, backup_path)
                backup["backup_path"] = str(backup_path)
            return backup
        if action.type == "disable_service" and action.unit:
            state = self.runner.run(["systemctl", "is-enabled", action.unit])
            return {"type": "unit_enabled_state", "unit": action.unit, "state": state.stdout.strip(), "returncode": state.returncode}
        return {"type": "none"}

    def _apply_action(self, action: Action) -> None:
        if action.type == "dropin":
            if not action.path or action.content is None:
                raise ValueError("dropin action requires path and content")
            path = Path(action.path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(action.content, encoding="utf-8")
            return
        if action.type in {"disable_service", "enable_service"}:
            if not action.command:
                raise ValueError(f"{action.type} action requires command")
            completed = self.runner.run(action.command)
            if completed.returncode != 0:
                raise RuntimeError(completed.stderr or completed.stdout)
            return
        raise ValueError(f"Unsupported action type: {action.type}")


def ensure_root_for_apply() -> None:
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        raise PermissionError("Applying optimizations requires root. Re-run with sudo.")

