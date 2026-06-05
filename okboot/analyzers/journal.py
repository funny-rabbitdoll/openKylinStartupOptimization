from __future__ import annotations

import re


_MONOTONIC_RE = re.compile(r"^\s*\[\s*(?P<seconds>\d+(?:\.\d+)?)\]")

LOGIN_READY_MARKERS = (
    "Started Display Manager",
    "Started Light Display Manager",
    "Started GNOME Display Manager",
    "Started Simple Desktop Display Manager",
    "Reached target Graphical Interface",
    "display-manager.service: Succeeded",
)

DESKTOP_READY_MARKERS = (
    "Started Session",
    "Reached target Current graphical user session",
    "Reached target GNOME Session",
    "ukui-panel",
    "ukui-session",
    "plasmashell",
    "gnome-shell",
)


def parse_monotonic_ms(line: str) -> float | None:
    match = _MONOTONIC_RE.match(line)
    if not match:
        return None
    return float(match.group("seconds")) * 1_000


def first_marker_time_ms(text: str, markers: tuple[str, ...]) -> tuple[float | None, str | None]:
    for line in text.splitlines():
        if any(marker in line for marker in markers):
            ms = parse_monotonic_ms(line)
            if ms is not None:
                return ms, line.strip()
    return None, None


def estimate_login_ready_ms(text: str) -> tuple[float | None, str]:
    ms, line = first_marker_time_ms(text, LOGIN_READY_MARKERS)
    if ms is None:
        return None, "No display-manager or graphical.target marker found in journal."
    return ms, f"Journal marker: {line}"


def estimate_desktop_ready_ms(text: str) -> tuple[float | None, str]:
    ms, line = first_marker_time_ms(text, DESKTOP_READY_MARKERS)
    if ms is None:
        return None, "No desktop session readiness marker found in journal."
    return ms, f"Journal marker: {line}"

