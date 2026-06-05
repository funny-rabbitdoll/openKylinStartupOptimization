import unittest

from okboot.agents.bottleneck import BottleneckAgent
from okboot.models import BootRun, ServiceMetric


class BottleneckAgentTest(unittest.TestCase):
    def test_critical_chain_bonus_keeps_wait_visible(self):
        boot = BootRun(
            run_id="test",
            services=[
                ServiceMetric(name="slow.service", duration_ms=5000),
                ServiceMetric(name="critical.service", duration_ms=3500, critical_chain=True),
            ],
        )
        ranked = BottleneckAgent().rank(boot, limit=2)
        self.assertEqual(ranked[0].name, "critical.service")
        self.assertIn("critical.service", boot.findings[0])


if __name__ == "__main__":
    unittest.main()

