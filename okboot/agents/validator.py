from __future__ import annotations

from okboot.models import ValidationResult
from okboot.shell import CommandRunner


class ValidatorAgent:
    def __init__(self, runner: CommandRunner | None = None) -> None:
        self.runner = runner or CommandRunner()

    def validate(self, run_id: str) -> ValidationResult:
        result = ValidationResult(run_id=run_id)
        checks = {
            "display_manager": ["systemctl", "is-active", "display-manager"],
            "dbus": ["systemctl", "is-active", "dbus"],
            "network": ["systemctl", "is-active", "NetworkManager"],
        }
        for name, command in checks.items():
            completed = self.runner.run(command)
            result.checks[name] = completed.stdout.strip() == "active"
            result.details[name] = completed.stdout.strip() or completed.stderr.strip()

        process_result = self.runner.run(["ps", "-eo", "comm,args"])
        processes = process_result.stdout.lower()
        result.checks["desktop_shell"] = any(name in processes for name in ("ukui", "kylin", "gnome-shell", "plasmashell"))
        result.checks["audio"] = any(name in processes for name in ("pipewire", "pulseaudio", "wireplumber"))
        result.checks["input_method"] = any(name in processes for name in ("fcitx", "ibus"))
        result.details["process_scan"] = "checked desktop shell, audio and input method process hints"
        return result

