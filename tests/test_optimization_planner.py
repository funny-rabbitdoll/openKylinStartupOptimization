import unittest

from okboot.agents.optimizer import OptimizerAgent
from okboot.models import BootRun, ServiceMetric


class OptimizationPlannerTest(unittest.TestCase):
    def test_does_not_disable_essential_units(self):
        boot = BootRun(
            run_id="test",
            services=[
                ServiceMetric(name="display-manager.service", duration_ms=9000),
                ServiceMetric(name="dbus.service", duration_ms=9000),
                ServiceMetric(name="NetworkManager.service", duration_ms=9000),
            ],
        )
        proposals = OptimizerAgent().propose(boot)
        self.assertEqual(proposals, [])

    def test_proposes_wait_online_disable(self):
        boot = BootRun(
            run_id="test",
            services=[ServiceMetric(name="NetworkManager-wait-online.service", duration_ms=5200)],
        )
        proposals = OptimizerAgent().propose(boot)
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0].apply_actions[0].type, "disable_service")


if __name__ == "__main__":
    unittest.main()

