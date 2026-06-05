from __future__ import annotations

from okboot.models import DesktopMetric


DISPLAY_MANAGERS = ("display-manager", "lightdm", "gdm", "gdm3", "sddm")
DESKTOP_HINTS = ("ukui", "kylin", "gnome-shell", "plasmashell", "xfce4-session", "mate-session")
INPUT_METHOD_HINTS = ("fcitx", "ibus")
AUDIO_HINTS = ("pipewire", "pulseaudio", "wireplumber")


def parse_is_active_output(text: str) -> dict[str, bool]:
    states: dict[str, bool] = {}
    service_order = ["display-manager", "dbus", "NetworkManager"]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines and all(len(line.split()) == 1 for line in lines):
        for service, state in zip(service_order, lines):
            states[service] = state == "active"
        return states
    for line in lines:
        parts = line.split()
        if len(parts) >= 2:
            states[parts[0]] = parts[1] == "active"
    return states


def infer_desktop_metric(systemctl_services: str, display_status: str, active_services: str, sessions: str, processes: str) -> DesktopMetric:
    active = parse_is_active_output(active_services)
    process_lower = processes.lower()
    session_lower = sessions.lower()
    status_lower = display_status.lower()

    display_manager = "unknown"
    for name in DISPLAY_MANAGERS:
        if name in status_lower or name in process_lower:
            display_manager = name
            break

    desktop_session = "unknown"
    for hint in DESKTOP_HINTS:
        if hint in process_lower or hint in session_lower:
            desktop_session = hint
            break

    common_apps = {
        "terminal": any(name in process_lower for name in ("mate-terminal", "gnome-terminal", "konsole", "xfce4-terminal", "kylin-terminal")),
        "file_manager": any(name in process_lower for name in ("peony", "nautilus", "dolphin", "thunar", "caja")),
        "settings": any(name in process_lower for name in ("kylin-control-center", "gnome-control-center", "systemsettings")),
    }

    evidence = []
    if "display-manager.service" in systemctl_services:
        evidence.append("systemctl service list contains display-manager.service")
    if desktop_session != "unknown":
        evidence.append(f"desktop process/session hint: {desktop_session}")

    return DesktopMetric(
        display_manager=display_manager,
        display_manager_active=active.get("display-manager", "active" in status_lower),
        dbus_active=active.get("dbus", False),
        network_manager_active=active.get("NetworkManager", active.get("network-manager", False)),
        audio_available=any(hint in process_lower for hint in AUDIO_HINTS),
        input_method_available=any(hint in process_lower for hint in INPUT_METHOD_HINTS),
        desktop_session=desktop_session,
        common_apps=common_apps,
        evidence=evidence,
    )
