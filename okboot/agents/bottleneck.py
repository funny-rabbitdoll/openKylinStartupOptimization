from __future__ import annotations

from okboot.models import BootRun, ServiceMetric


class BottleneckAgent:
    def rank(self, boot: BootRun, limit: int = 15) -> list[ServiceMetric]:
        def score(service: ServiceMetric) -> float:
            critical_bonus = 2_000 if service.critical_chain else 0
            dependency_bonus = min(len(service.dependencies), 20) * 20
            return service.duration_ms + critical_bonus + dependency_bonus

        ranked = sorted(boot.services, key=score, reverse=True)
        boot.findings = [
            f"{service.name}: {service.duration_ms:.0f} ms"
            + (" on critical chain" if service.critical_chain else "")
            for service in ranked[:limit]
        ]
        return ranked[:limit]

