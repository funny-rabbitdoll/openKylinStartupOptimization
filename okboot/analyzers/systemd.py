from __future__ import annotations

import re
from dataclasses import dataclass

from okboot.models import ServiceMetric


_DURATION_RE = re.compile(r"(?:(?P<min>\d+(?:\.\d+)?)min\s*)?(?:(?P<s>\d+(?:\.\d+)?)s\s*)?(?:(?P<ms>\d+(?:\.\d+)?)ms)?")
_BLAME_RE = re.compile(r"^\s*(?P<duration>(?:\d+(?:\.\d+)?min\s*)?(?:\d+(?:\.\d+)?s\s*)?(?:\d+(?:\.\d+)?ms)?)\s+(?P<unit>\S+)\s*$")
_TIME_TOTAL_RE = re.compile(r"=\s*(?P<total>[\d.]+)(?P<unit>ms|s|min)\b")
_TIME_USERSPACE_RE = re.compile(r"\+\s*(?P<userspace>[\d.]+)(?P<unit>ms|s|min)\s+\(userspace\)")
_TIME_COMPONENT_RE = re.compile(r"(?P<value>[\d.]+)(?P<unit>ms|s|min)\s+\((?P<label>[^)]+)\)")
_GRAPHICAL_REACHED_RE = re.compile(r"graphical\.target reached after (?P<value>[\d.]+)(?P<unit>ms|s|min)")
_CRITICAL_LINE_RE = re.compile(
    r"(?P<unit>[A-Za-z0-9_.@\\:-]+\.(?:service|target|socket|device|mount|path|timer))"
    r"(?:\s+@(?P<at>[\d.]+)(?P<at_unit>ms|s|min))?"
    r"(?:\s+\+(?P<duration>[\d.]+)(?P<duration_unit>ms|s|min))?"
)
_DOT_EDGE_RE = re.compile(r'"(?P<src>[^"]+)"\s*->\s*"(?P<dst>[^"]+)"')


@dataclass
class SystemdTiming:
    total_ms: float | None = None
    userspace_ms: float | None = None
    graphical_reached_ms: float | None = None


def parse_duration_ms(value: str) -> float:
    value = value.strip()
    if not value:
        return 0.0
    match = _DURATION_RE.fullmatch(value)
    if not match:
        return 0.0
    minutes = float(match.group("min") or 0)
    seconds = float(match.group("s") or 0)
    millis = float(match.group("ms") or 0)
    return minutes * 60_000 + seconds * 1_000 + millis


def _unit_to_ms(value: str, unit: str) -> float:
    number = float(value)
    if unit == "min":
        return number * 60_000
    if unit == "s":
        return number * 1_000
    return number


def parse_systemd_time(text: str) -> SystemdTiming:
    timing = SystemdTiming()
    counted_labels = {"kernel", "initrd", "userspace"}
    counted_total = 0.0
    saw_counted_component = False
    for component in _TIME_COMPONENT_RE.finditer(text):
        label = component.group("label").strip()
        if label in counted_labels:
            counted_total += _unit_to_ms(component.group("value"), component.group("unit"))
            saw_counted_component = True
    total = _TIME_TOTAL_RE.search(text)
    if saw_counted_component:
        timing.total_ms = counted_total
    elif total:
        timing.total_ms = _unit_to_ms(total.group("total"), total.group("unit"))
    userspace = _TIME_USERSPACE_RE.search(text)
    if userspace:
        timing.userspace_ms = _unit_to_ms(userspace.group("userspace"), userspace.group("unit"))
    graphical = _GRAPHICAL_REACHED_RE.search(text)
    if graphical:
        timing.graphical_reached_ms = _unit_to_ms(graphical.group("value"), graphical.group("unit"))
    return timing


def parse_blame(text: str) -> list[ServiceMetric]:
    services: list[ServiceMetric] = []
    for line in text.splitlines():
        match = _BLAME_RE.match(line)
        if not match:
            continue
        unit = match.group("unit")
        duration = parse_duration_ms(match.group("duration"))
        services.append(
            ServiceMetric(
                name=unit,
                duration_ms=duration,
                evidence=[f"systemd-analyze blame: {line.strip()}"],
            )
        )
    return services


def parse_critical_chain(text: str) -> dict[str, tuple[float | None, float | None]]:
    units: dict[str, tuple[float | None, float | None]] = {}
    for line in text.splitlines():
        match = _CRITICAL_LINE_RE.search(line)
        if not match:
            continue
        at_ms = None
        duration_ms = None
        if match.group("at"):
            at_ms = _unit_to_ms(match.group("at"), match.group("at_unit"))
        if match.group("duration"):
            duration_ms = _unit_to_ms(match.group("duration"), match.group("duration_unit"))
        units[match.group("unit")] = (at_ms, duration_ms)
    return units


def merge_critical_chain(services: list[ServiceMetric], critical: dict[str, tuple[float | None, float | None]]) -> list[ServiceMetric]:
    by_name = {service.name: service for service in services}
    for unit, (at_ms, duration_ms) in critical.items():
        service = by_name.get(unit)
        if service is None:
            service = ServiceMetric(name=unit)
            by_name[unit] = service
        service.critical_chain = True
        service.critical_at_ms = at_ms
        if duration_ms and service.duration_ms == 0:
            service.duration_ms = duration_ms
        service.evidence.append(f"systemd critical-chain: {unit}")
    return sorted(by_name.values(), key=lambda item: item.duration_ms, reverse=True)


def parse_dot_dependencies(text: str) -> dict[str, list[str]]:
    dependencies: dict[str, list[str]] = {}
    for line in text.splitlines():
        match = _DOT_EDGE_RE.search(line)
        if not match:
            continue
        src = match.group("src")
        dst = match.group("dst")
        dependencies.setdefault(src, []).append(dst)
    return dependencies


def attach_dependencies(services: list[ServiceMetric], dependencies: dict[str, list[str]]) -> list[ServiceMetric]:
    for service in services:
        service.dependencies = dependencies.get(service.name, [])
    return services
