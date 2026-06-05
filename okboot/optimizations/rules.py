from __future__ import annotations

from dataclasses import dataclass

from okboot.config import SYSTEMD_SYSTEM_DIR
from okboot.models import Action, BootRun, OptimizationProposal, RiskLevel, ServiceMetric


ESSENTIAL_UNITS = {
    "display-manager.service",
    "dbus.service",
    "NetworkManager.service",
    "systemd-logind.service",
    "systemd-journald.service",
    "systemd-udevd.service",
    "graphical.target",
    "multi-user.target",
}

OPTIONAL_DESKTOP_UNITS = {
    "bluetooth.service": "Disable Bluetooth startup if the machine does not need Bluetooth during boot.",
    "cups.service": "Disable printing service startup if printing is not needed immediately after login.",
    "ModemManager.service": "Disable modem probing if the machine does not use mobile broadband.",
    "apt-daily.service": "Defer package metadata maintenance away from boot-critical windows.",
    "apt-daily-upgrade.service": "Defer package upgrade maintenance away from boot-critical windows.",
    "man-db.service": "Avoid documentation index work during startup.",
    "updatedb.service": "Avoid file index work during startup.",
}

WAIT_ONLINE_UNITS = {
    "NetworkManager-wait-online.service",
    "systemd-networkd-wait-online.service",
}


@dataclass(frozen=True)
class OptimizationRuleSet:
    optional_service_threshold_ms: float = 500.0
    wait_online_threshold_ms: float = 1_000.0
    timeout_threshold_ms: float = 8_000.0

    @classmethod
    def default(cls) -> "OptimizationRuleSet":
        return cls()

    def evaluate(self, boot: BootRun) -> list[OptimizationProposal]:
        proposals: list[OptimizationProposal] = []
        for service in boot.services:
            if service.name in ESSENTIAL_UNITS:
                continue
            if service.name in WAIT_ONLINE_UNITS and service.duration_ms >= self.wait_online_threshold_ms:
                proposals.append(self._disable_wait_online(service))
            elif service.name in OPTIONAL_DESKTOP_UNITS and service.duration_ms >= self.optional_service_threshold_ms:
                proposals.append(self._disable_optional_service(service))
            elif service.duration_ms >= self.timeout_threshold_ms and not service.critical_chain:
                proposals.append(self._timeout_review(service))
        risk_order = {RiskLevel.SAFE: 0, RiskLevel.MEDIUM: 1, RiskLevel.RISKY: 2}
        return sorted(proposals, key=lambda item: (risk_order[item.risk], -item.expected_saving_ms))

    def _disable_wait_online(self, service: ServiceMetric) -> OptimizationProposal:
        return OptimizationProposal(
            id=f"disable-{service.name}",
            title=f"Review disabling {service.name}",
            unit=service.name,
            risk=RiskLevel.MEDIUM,
            expected_saving_ms=service.duration_ms,
            evidence=service.evidence + [f"{service.name} waited {service.duration_ms:.0f} ms during boot."],
            apply_actions=[
                Action(
                    type="disable_service",
                    unit=service.name,
                    command=["systemctl", "disable", service.name],
                    description="Disable boot-time wait-online unit. NetworkManager remains enabled.",
                )
            ],
            rollback_actions=[
                Action(
                    type="enable_service",
                    unit=service.name,
                    command=["systemctl", "enable", service.name],
                    description="Re-enable wait-online unit.",
                )
            ],
            rationale=(
                "Desktop users usually need NetworkManager itself, not a boot-blocking online wait. "
                "Apply only if no boot-time workload depends on fully online networking."
            ),
        )

    def _disable_optional_service(self, service: ServiceMetric) -> OptimizationProposal:
        return OptimizationProposal(
            id=f"optional-{service.name}",
            title=f"Review optional startup service {service.name}",
            unit=service.name,
            risk=RiskLevel.MEDIUM,
            expected_saving_ms=min(service.duration_ms, service.duration_ms * 0.8),
            evidence=service.evidence + [f"{service.name} consumed {service.duration_ms:.0f} ms."],
            apply_actions=[
                Action(
                    type="disable_service",
                    unit=service.name,
                    command=["systemctl", "disable", service.name],
                    description=OPTIONAL_DESKTOP_UNITS[service.name],
                )
            ],
            rollback_actions=[
                Action(
                    type="enable_service",
                    unit=service.name,
                    command=["systemctl", "enable", service.name],
                    description=f"Re-enable {service.name}.",
                )
            ],
            rationale=OPTIONAL_DESKTOP_UNITS[service.name],
        )

    def _timeout_review(self, service: ServiceMetric) -> OptimizationProposal:
        dropin = SYSTEMD_SYSTEM_DIR / service.name / "okboot-optimization.conf"
        return OptimizationProposal(
            id=f"timeout-review-{service.name}",
            title=f"Cap excessive startup timeout for {service.name}",
            unit=service.name,
            risk=RiskLevel.RISKY,
            expected_saving_ms=max(service.duration_ms - self.timeout_threshold_ms, 0),
            evidence=service.evidence + [f"{service.name} exceeded {self.timeout_threshold_ms:.0f} ms."],
            apply_actions=[
                Action(
                    type="dropin",
                    unit=service.name,
                    path=str(dropin),
                    content="[Service]\nTimeoutStartSec=8s\n",
                    description="Create a systemd drop-in that caps TimeoutStartSec at 8 seconds.",
                )
            ],
            rollback_actions=[
                Action(
                    type="remove_file",
                    unit=service.name,
                    path=str(dropin),
                    description="Remove okboot TimeoutStartSec drop-in.",
                )
            ],
            rationale=(
                "This is risky because shortening a timeout can expose latent service failures. "
                "Use only after confirming the service is not required for desktop readiness."
            ),
        )
