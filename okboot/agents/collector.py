from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from okboot.config import AppConfig
from okboot.models import CommandRecord, to_plain
from okboot.shell import CommandRunner


class CollectorAgent:
    def __init__(self, config: AppConfig, runner: CommandRunner | None = None) -> None:
        self.config = config
        self.runner = runner or CommandRunner()

    def collect(self, boot_id: str = "current", previous: bool = False) -> str:
        self.config.ensure()
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_dir = self.config.run_dir(run_id)
        raw_dir = run_dir / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)

        boot_selector = ["-b", "-1"] if previous else (["-b", boot_id] if boot_id != "current" else ["-b"])
        commands: dict[str, list[str]] = {
            "systemd_time": ["systemd-analyze", "time"],
            "systemd_blame": ["systemd-analyze", "blame", "--no-pager"],
            "systemd_critical_chain": ["systemd-analyze", "critical-chain", "--no-pager"],
            "systemd_dot": ["systemd-analyze", "dot", "--order", "--require"],
            "journal": ["journalctl", *boot_selector, "-o", "short-monotonic", "--no-pager"],
            "systemctl_services": ["systemctl", "--all", "--no-pager", "--type=service"],
            "display_manager_status": ["systemctl", "status", "display-manager", "--no-pager"],
            "active_core_services": ["systemctl", "is-active", "display-manager", "dbus", "NetworkManager"],
            "login_sessions": ["loginctl", "list-sessions", "--no-legend"],
            "processes": ["ps", "-eo", "pid,comm,args"],
        }

        manifest: dict[str, object] = {"run_id": run_id, "boot_id": boot_id, "raw_files": {}, "commands": {}}
        for name, command in commands.items():
            result = self.runner.run(command, timeout=120 if name in {"journal", "systemd_dot"} else 60)
            stdout_path = raw_dir / f"{name}.txt"
            stderr_path = raw_dir / f"{name}.stderr.txt"
            stdout_path.write_text(result.stdout, encoding="utf-8", errors="replace")
            stderr_path.write_text(result.stderr, encoding="utf-8", errors="replace")
            manifest["raw_files"][name] = str(stdout_path)
            manifest["commands"][name] = to_plain(CommandRecord(result.command, result.returncode, result.stdout, result.stderr))

        (run_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return run_id


def latest_run_id(config: AppConfig) -> str:
    if not config.runs_dir.exists():
        raise FileNotFoundError("No .okboot/runs directory found. Run collect first.")
    runs = sorted(path.name for path in config.runs_dir.iterdir() if path.is_dir())
    if not runs:
        raise FileNotFoundError("No collected runs found. Run collect first.")
    return runs[-1]


def load_raw_text(run_dir: Path, name: str) -> str:
    path = run_dir / "raw" / f"{name}.txt"
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")

