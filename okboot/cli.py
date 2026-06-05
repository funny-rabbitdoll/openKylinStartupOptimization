from __future__ import annotations

import argparse
import json
from pathlib import Path

from okboot.agents.bottleneck import BottleneckAgent
from okboot.agents.collector import CollectorAgent, latest_run_id
from okboot.agents.llm import LLMAgent, make_llm_client
from okboot.agents.optimizer import OptimizerAgent
from okboot.agents.reporter import ReporterAgent
from okboot.agents.timeline import TimelineAgent
from okboot.agents.validator import ValidatorAgent
from okboot.config import AppConfig
from okboot.models import ValidationResult, boot_run_from_dict, to_plain
from okboot.optimizations.applier import OptimizationApplier, ensure_root_for_apply
from okboot.optimizations.planner import load_proposals, save_proposals
from okboot.optimizations.rollback import RollbackManager


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = AppConfig.default()
    config.ensure()
    return args.handler(args, config)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="okboot", description="openKylin startup performance analysis toolkit")
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect", help="collect current boot data")
    collect.add_argument("--boot-id", default="current", help="journal boot id or 'current'")
    collect.add_argument("--previous", action="store_true", help="collect previous boot")
    collect.set_defaults(handler=cmd_collect)

    analyze = sub.add_parser("analyze", help="parse collected data and rank bottlenecks")
    analyze.add_argument("--run-id", default=None)
    analyze.set_defaults(handler=cmd_analyze)

    propose = sub.add_parser("propose", help="generate optimization proposals")
    propose.add_argument("--run-id", default=None)
    propose.set_defaults(handler=cmd_propose)

    apply_cmd = sub.add_parser("apply", help="interactively apply optimization proposals")
    apply_cmd.add_argument("--run-id", default=None)
    apply_cmd.add_argument("--yes", action="store_true", help="apply all allowed proposals without prompting")
    apply_cmd.add_argument("--include-risky", action="store_true", help="include risky proposals")
    apply_cmd.set_defaults(handler=cmd_apply)

    validate = sub.add_parser("validate", help="validate desktop and base service health")
    validate.add_argument("--run-id", default=None)
    validate.set_defaults(handler=cmd_validate)

    report = sub.add_parser("report", help="render markdown or json report")
    report.add_argument("--run-id", default=None)
    report.add_argument("--format", choices=["markdown", "json"], default="markdown")
    report.add_argument("--llm", choices=["none", "deepseek"], default="none", help="add optional LLM explanation")
    report.set_defaults(handler=cmd_report)

    rollback = sub.add_parser("rollback", help="rollback optimizations for a run")
    rollback.add_argument("--run-id", required=True)
    rollback.set_defaults(handler=cmd_rollback)
    return parser


def resolve_run_id(config: AppConfig, run_id: str | None) -> str:
    return run_id or latest_run_id(config)


def analysis_path(config: AppConfig, run_id: str) -> Path:
    return config.run_dir(run_id) / "analysis.json"


def proposals_path(config: AppConfig, run_id: str) -> Path:
    return config.run_dir(run_id) / "proposals.json"


def validation_path(config: AppConfig, run_id: str) -> Path:
    return config.run_dir(run_id) / "validation.json"


def save_analysis(config: AppConfig, boot) -> None:
    path = analysis_path(config, boot.run_id)
    path.write_text(json.dumps(to_plain(boot), ensure_ascii=False, indent=2), encoding="utf-8")


def load_analysis(config: AppConfig, run_id: str):
    path = analysis_path(config, run_id)
    if not path.exists():
        return cmd_analyze(argparse.Namespace(run_id=run_id), config, return_boot=True)
    return boot_run_from_dict(json.loads(path.read_text(encoding="utf-8")))


def cmd_collect(args: argparse.Namespace, config: AppConfig) -> int:
    run_id = CollectorAgent(config).collect(boot_id=args.boot_id, previous=args.previous)
    print(f"Collected boot data: {run_id}")
    print(f"Raw data: {config.run_dir(run_id) / 'raw'}")
    return 0


def cmd_analyze(args: argparse.Namespace, config: AppConfig, return_boot: bool = False):
    run_id = resolve_run_id(config, args.run_id)
    boot = TimelineAgent(config).analyze(run_id)
    BottleneckAgent().rank(boot)
    save_analysis(config, boot)
    if return_boot:
        return boot
    print(f"Analysis written: {analysis_path(config, run_id)}")
    for finding in boot.findings[:10]:
        print(f"- {finding}")
    return 0


def cmd_propose(args: argparse.Namespace, config: AppConfig) -> int:
    run_id = resolve_run_id(config, args.run_id)
    boot = load_analysis(config, run_id)
    proposals = OptimizerAgent().propose(boot)
    save_proposals(proposals_path(config, run_id), proposals)
    print(f"Proposals written: {proposals_path(config, run_id)}")
    for proposal in proposals:
        print(f"- [{proposal.risk.value}] {proposal.title}: ~{proposal.expected_saving_ms:.0f} ms")
    return 0


def cmd_apply(args: argparse.Namespace, config: AppConfig) -> int:
    ensure_root_for_apply()
    run_id = resolve_run_id(config, args.run_id)
    path = proposals_path(config, run_id)
    proposals = load_proposals(path)
    if not proposals:
        boot = load_analysis(config, run_id)
        proposals = OptimizerAgent().propose(boot)
        save_proposals(path, proposals)
    log_path = OptimizationApplier().apply(run_id, proposals, include_risky=args.include_risky, assume_yes=args.yes)
    print(f"Apply log written: {log_path}")
    return 0


def cmd_validate(args: argparse.Namespace, config: AppConfig) -> int:
    run_id = resolve_run_id(config, args.run_id)
    result = ValidatorAgent().validate(run_id)
    validation_path(config, run_id).write_text(json.dumps(to_plain(result), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Validation written: {validation_path(config, run_id)}")
    print(f"Overall: {'passed' if result.passed else 'failed'}")
    return 0 if result.passed else 2


def cmd_report(args: argparse.Namespace, config: AppConfig) -> int:
    run_id = resolve_run_id(config, args.run_id)
    boot = load_analysis(config, run_id)
    proposals = load_proposals(proposals_path(config, run_id))
    validation = None
    vpath = validation_path(config, run_id)
    if vpath.exists():
        validation = ValidationResult(**json.loads(vpath.read_text(encoding="utf-8")))
    reporter = ReporterAgent()
    llm_summary = None
    if args.llm != "none" and args.format == "markdown":
        llm_summary = LLMAgent(make_llm_client(args.llm)).explain(boot, proposals)
    if args.format == "json":
        content = reporter.render_json(boot, proposals, validation)
        out = config.run_dir(run_id) / "report.json"
    else:
        content = reporter.render_markdown(boot, proposals, validation, llm_summary)
        out = config.run_dir(run_id) / "report.md"
    out.write_text(content, encoding="utf-8")
    print(f"Report written: {out}")
    return 0


def cmd_rollback(args: argparse.Namespace, config: AppConfig) -> int:
    ensure_root_for_apply()
    RollbackManager().rollback(args.run_id)
    print(f"Rolled back optimizations for run: {args.run_id}")
    return 0
