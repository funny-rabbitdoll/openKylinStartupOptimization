from __future__ import annotations

from okboot.agents.collector import load_raw_text
from okboot.analyzers.desktop import infer_desktop_metric
from okboot.analyzers.journal import estimate_desktop_ready_ms, estimate_login_ready_ms
from okboot.analyzers.systemd import (
    attach_dependencies,
    merge_critical_chain,
    parse_blame,
    parse_critical_chain,
    parse_dot_dependencies,
    parse_systemd_time,
)
from okboot.config import AppConfig
from okboot.models import BootRun


class TimelineAgent:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def analyze(self, run_id: str) -> BootRun:
        run_dir = self.config.run_dir(run_id)
        systemd_time = load_raw_text(run_dir, "systemd_time")
        blame = load_raw_text(run_dir, "systemd_blame")
        critical_chain = load_raw_text(run_dir, "systemd_critical_chain")
        dot = load_raw_text(run_dir, "systemd_dot")
        journal = load_raw_text(run_dir, "journal")
        systemctl_services = load_raw_text(run_dir, "systemctl_services")
        display_status = load_raw_text(run_dir, "display_manager_status")
        active_core = load_raw_text(run_dir, "active_core_services")
        sessions = load_raw_text(run_dir, "login_sessions")
        processes = load_raw_text(run_dir, "processes")

        timing = parse_systemd_time(systemd_time)
        services = parse_blame(blame)
        services = merge_critical_chain(services, parse_critical_chain(critical_chain))
        services = attach_dependencies(services, parse_dot_dependencies(dot))
        login_ready_ms, login_evidence = estimate_login_ready_ms(journal)
        desktop_ready_ms, desktop_evidence = estimate_desktop_ready_ms(journal)
        if login_ready_ms is None:
            login_ready_ms = timing.graphical_reached_ms
            login_evidence = "Fallback: graphical.target reached time from systemd-analyze time."

        desktop = infer_desktop_metric(systemctl_services, display_status, active_core, sessions, processes)
        desktop.evidence.extend([login_evidence, desktop_evidence])

        login_to_desktop = None
        if login_ready_ms is not None and desktop_ready_ms is not None and desktop_ready_ms >= login_ready_ms:
            login_to_desktop = desktop_ready_ms - login_ready_ms

        boot = BootRun(
            run_id=run_id,
            userspace_ms=timing.userspace_ms,
            total_ms=timing.total_ms,
            login_ready_ms=login_ready_ms,
            desktop_ready_ms=desktop_ready_ms,
            kernel_done_to_login_ready_ms=login_ready_ms,
            login_to_desktop_ready_ms=login_to_desktop,
            timing_method=(
                "BIOS/UEFI, firmware and Grub menu time are excluded. "
                "Login readiness uses journal display-manager/graphical target markers with systemd fallback; "
                "desktop readiness uses journal session and desktop shell markers."
            ),
            services=services,
            desktop=desktop,
            raw_files={
                "systemd_time": "raw/systemd_time.txt",
                "systemd_blame": "raw/systemd_blame.txt",
                "systemd_critical_chain": "raw/systemd_critical_chain.txt",
                "journal": "raw/journal.txt",
            },
        )
        return boot

