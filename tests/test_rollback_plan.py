import tempfile
import unittest
from pathlib import Path

from okboot.models import Action, OptimizationProposal, RiskLevel
from okboot.optimizations.applier import OptimizationApplier


class FakeRunner:
    def __init__(self):
        self.commands = []

    def run(self, command, timeout=None):
        self.commands.append(list(command))
        return type("Result", (), {"returncode": 0, "stdout": "enabled\n", "stderr": ""})()


class RollbackPlanTest(unittest.TestCase):
    def test_apply_log_contains_backup_for_disable_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner = FakeRunner()
            proposal = OptimizationProposal(
                id="p1",
                title="disable wait online",
                unit="NetworkManager-wait-online.service",
                risk=RiskLevel.MEDIUM,
                expected_saving_ms=5200,
                evidence=["test evidence"],
                apply_actions=[
                    Action(
                        type="disable_service",
                        unit="NetworkManager-wait-online.service",
                        command=["systemctl", "disable", "NetworkManager-wait-online.service"],
                    )
                ],
                rollback_actions=[
                    Action(
                        type="enable_service",
                        unit="NetworkManager-wait-online.service",
                        command=["systemctl", "enable", "NetworkManager-wait-online.service"],
                    )
                ],
                rationale="test",
            )
            log_path = OptimizationApplier(Path(tmp), runner=runner).apply("run1", [proposal], assume_yes=True)
            content = log_path.read_text(encoding="utf-8")
            self.assertIn("unit_enabled_state", content)
            self.assertIn("NetworkManager-wait-online.service", content)


if __name__ == "__main__":
    unittest.main()

