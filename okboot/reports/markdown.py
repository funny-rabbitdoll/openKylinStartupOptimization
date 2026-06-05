from __future__ import annotations

from okboot.models import BootRun, OptimizationProposal, ValidationResult


def _fmt_ms(value: float | None) -> str:
    if value is None:
        return "unknown"
    return f"{value / 1000:.3f}s"


def render_markdown_report(
    boot: BootRun,
    proposals: list[OptimizationProposal],
    validation: ValidationResult | None = None,
    llm_summary: str | None = None,
) -> str:
    lines = [
        "# openKylin Startup Analysis Report",
        "",
        f"- Run ID: `{boot.run_id}`",
        f"- Total startup time: {_fmt_ms(boot.total_ms)}",
        f"- Userspace time: {_fmt_ms(boot.userspace_ms)}",
        f"- Login UI ready: {_fmt_ms(boot.login_ready_ms)}",
        f"- Desktop ready: {_fmt_ms(boot.desktop_ready_ms)}",
        f"- Login to desktop ready: {_fmt_ms(boot.login_to_desktop_ready_ms)}",
        "",
        "## Timing Method",
        "",
        boot.timing_method or "Not recorded.",
        "",
        "## Critical Bottlenecks",
        "",
    ]
    if boot.findings:
        lines.extend(f"- {item}" for item in boot.findings)
    else:
        lines.append("- No bottleneck ranking has been generated.")

    lines.extend(["", "## Desktop Readiness", ""])
    desktop = boot.desktop
    lines.extend(
        [
            f"- Display manager: {desktop.display_manager} ({'active' if desktop.display_manager_active else 'not active/unknown'})",
            f"- dbus: {'active' if desktop.dbus_active else 'not active/unknown'}",
            f"- NetworkManager: {'active' if desktop.network_manager_active else 'not active/unknown'}",
            f"- Audio: {'available' if desktop.audio_available else 'not detected'}",
            f"- Input method: {'available' if desktop.input_method_available else 'not detected'}",
            f"- Desktop session: {desktop.desktop_session}",
        ]
    )
    for item in desktop.evidence:
        lines.append(f"- Evidence: {item}")

    lines.extend(["", "## Optimization Proposals", ""])
    if proposals:
        for proposal in proposals:
            lines.extend(
                [
                    f"### {proposal.title}",
                    "",
                    f"- Unit: `{proposal.unit}`",
                    f"- Risk: `{proposal.risk.value}`",
                    f"- Expected saving: {_fmt_ms(proposal.expected_saving_ms)}",
                    f"- Rationale: {proposal.rationale}",
                ]
            )
            for item in proposal.evidence[:4]:
                lines.append(f"- Evidence: {item}")
            lines.append("")
    else:
        lines.append("No optimization proposals generated.")

    if validation:
        lines.extend(["", "## Validation", ""])
        lines.append(f"- Overall: {'passed' if validation.passed else 'failed'}")
        for name, passed in validation.checks.items():
            lines.append(f"- {name}: {'ok' if passed else 'failed'}")

    if llm_summary:
        lines.extend(["", "## Agent Explanation", "", llm_summary.strip()])

    return "\n".join(lines).rstrip() + "\n"
