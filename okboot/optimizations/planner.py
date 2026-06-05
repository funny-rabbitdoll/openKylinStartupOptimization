from __future__ import annotations

import json
from pathlib import Path

from okboot.models import OptimizationProposal, proposal_from_dict, to_plain


def save_proposals(path: Path, proposals: list[OptimizationProposal]) -> None:
    path.write_text(json.dumps([to_plain(item) for item in proposals], ensure_ascii=False, indent=2), encoding="utf-8")


def load_proposals(path: Path) -> list[OptimizationProposal]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [proposal_from_dict(item) for item in data]

