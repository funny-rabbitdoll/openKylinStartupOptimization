from __future__ import annotations

from okboot.models import BootRun, OptimizationProposal
from okboot.optimizations.rules import OptimizationRuleSet


class OptimizerAgent:
    def __init__(self, rules: OptimizationRuleSet | None = None) -> None:
        self.rules = rules or OptimizationRuleSet.default()

    def propose(self, boot: BootRun) -> list[OptimizationProposal]:
        return self.rules.evaluate(boot)

