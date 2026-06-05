from __future__ import annotations

import json

from okboot.models import BootRun, OptimizationProposal, ValidationResult, to_plain


def render_json_report(boot: BootRun, proposals: list[OptimizationProposal], validation: ValidationResult | None = None) -> str:
    return json.dumps(
        {
            "boot": to_plain(boot),
            "proposals": to_plain(proposals),
            "validation": to_plain(validation) if validation else None,
        },
        ensure_ascii=False,
        indent=2,
    )

