from __future__ import annotations

from okboot.models import BootRun, OptimizationProposal, ValidationResult
from okboot.reports.json_report import render_json_report
from okboot.reports.markdown import render_markdown_report


class ReporterAgent:
    def render_markdown(
        self,
        boot: BootRun,
        proposals: list[OptimizationProposal] | None = None,
        validation: ValidationResult | None = None,
        llm_summary: str | None = None,
    ) -> str:
        return render_markdown_report(boot, proposals or [], validation, llm_summary)

    def render_json(
        self,
        boot: BootRun,
        proposals: list[OptimizationProposal] | None = None,
        validation: ValidationResult | None = None,
    ) -> str:
        return render_json_report(boot, proposals or [], validation)
