from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from enum import Enum
from typing import Any


class RiskLevel(str, Enum):
    SAFE = "safe"
    MEDIUM = "medium"
    RISKY = "risky"


@dataclass
class CommandRecord:
    command: list[str]
    returncode: int
    stdout: str
    stderr: str


@dataclass
class ServiceMetric:
    name: str
    duration_ms: float = 0.0
    state: str = "unknown"
    critical_chain: bool = False
    critical_at_ms: float | None = None
    dependencies: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)


@dataclass
class DesktopMetric:
    display_manager: str = "unknown"
    display_manager_active: bool = False
    dbus_active: bool = False
    network_manager_active: bool = False
    audio_available: bool = False
    input_method_available: bool = False
    desktop_session: str = "unknown"
    common_apps: dict[str, bool] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)


@dataclass
class BootRun:
    run_id: str
    boot_id: str = "current"
    kernel_done_to_login_ready_ms: float | None = None
    login_to_desktop_ready_ms: float | None = None
    userspace_ms: float | None = None
    total_ms: float | None = None
    login_ready_ms: float | None = None
    desktop_ready_ms: float | None = None
    timing_method: str = ""
    services: list[ServiceMetric] = field(default_factory=list)
    desktop: DesktopMetric = field(default_factory=DesktopMetric)
    raw_files: dict[str, str] = field(default_factory=dict)
    findings: list[str] = field(default_factory=list)


@dataclass
class Action:
    type: str
    unit: str | None = None
    path: str | None = None
    content: str | None = None
    command: list[str] = field(default_factory=list)
    description: str = ""


@dataclass
class OptimizationProposal:
    id: str
    title: str
    unit: str
    risk: RiskLevel
    expected_saving_ms: float
    evidence: list[str]
    apply_actions: list[Action]
    rollback_actions: list[Action]
    rationale: str
    enabled_by_default: bool = False


@dataclass
class ValidationResult:
    run_id: str
    checks: dict[str, bool] = field(default_factory=dict)
    details: dict[str, str] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(self.checks.values()) if self.checks else False


def to_plain(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {key: to_plain(item) for key, item in asdict(value).items()}
    if isinstance(value, list):
        return [to_plain(item) for item in value]
    if isinstance(value, dict):
        return {key: to_plain(item) for key, item in value.items()}
    return value


def service_from_dict(data: dict[str, Any]) -> ServiceMetric:
    return ServiceMetric(**data)


def desktop_from_dict(data: dict[str, Any]) -> DesktopMetric:
    return DesktopMetric(**data)


def boot_run_from_dict(data: dict[str, Any]) -> BootRun:
    services = [service_from_dict(item) for item in data.get("services", [])]
    desktop = desktop_from_dict(data.get("desktop", {}))
    payload = dict(data)
    payload["services"] = services
    payload["desktop"] = desktop
    return BootRun(**payload)


def action_from_dict(data: dict[str, Any]) -> Action:
    return Action(**data)


def proposal_from_dict(data: dict[str, Any]) -> OptimizationProposal:
    payload = dict(data)
    payload["risk"] = RiskLevel(payload["risk"])
    payload["apply_actions"] = [action_from_dict(item) for item in payload.get("apply_actions", [])]
    payload["rollback_actions"] = [action_from_dict(item) for item in payload.get("rollback_actions", [])]
    return OptimizationProposal(**payload)

