from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    project_root: Path
    state_dir: Path
    runs_dir: Path

    @classmethod
    def default(cls, project_root: Path | None = None) -> "AppConfig":
        root = project_root or Path.cwd()
        state = root / ".okboot"
        return cls(project_root=root, state_dir=state, runs_dir=state / "runs")

    def ensure(self) -> None:
        self.runs_dir.mkdir(parents=True, exist_ok=True)

    def run_dir(self, run_id: str) -> Path:
        return self.runs_dir / run_id


BACKUP_ROOT = Path("/var/lib/okboot/backups")
SYSTEMD_SYSTEM_DIR = Path("/etc/systemd/system")

