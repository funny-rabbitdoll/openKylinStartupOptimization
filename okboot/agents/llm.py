from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod

from okboot.models import BootRun, OptimizationProposal, to_plain


class LLMClient(ABC):
    @abstractmethod
    def complete(self, prompt: str) -> str:
        raise NotImplementedError


class NullLLMClient(LLMClient):
    def complete(self, prompt: str) -> str:
        return "LLM disabled; using deterministic rule-based analysis."


class DeepSeekClient(LLMClient):
    """Placeholder for user-supplied DeepSeek API integration."""

    def __init__(self) -> None:
        self.api_key = os.getenv("DEEPSEEK_API_KEY", "")
        self.base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        self.model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    def complete(self, prompt: str) -> str:
        if not self.api_key:
            return NullLLMClient().complete(prompt)
        return (
            "DeepSeekClient is configured but the HTTP call is intentionally left for later. "
            "Implement this method with the official DeepSeek API request."
        )


def make_llm_client(provider: str | None = None) -> LLMClient:
    if provider == "deepseek" or os.getenv("DEEPSEEK_API_KEY"):
        return DeepSeekClient()
    return NullLLMClient()


class LLMAgent:
    def __init__(self, client: LLMClient | None = None) -> None:
        self.client = client or make_llm_client()

    def explain(self, boot: BootRun, proposals: list[OptimizationProposal]) -> str:
        payload = {
            "metrics": {
                "run_id": boot.run_id,
                "total_ms_excluding_firmware_loader": boot.total_ms,
                "userspace_ms": boot.userspace_ms,
                "login_ready_ms": boot.login_ready_ms,
                "desktop_ready_ms": boot.desktop_ready_ms,
                "timing_method": boot.timing_method,
            },
            "findings": boot.findings[:15],
            "desktop": to_plain(boot.desktop),
            "proposals": [
                {
                    "title": proposal.title,
                    "unit": proposal.unit,
                    "risk": proposal.risk.value,
                    "expected_saving_ms": proposal.expected_saving_ms,
                    "evidence": proposal.evidence[:4],
                    "rationale": proposal.rationale,
                }
                for proposal in proposals
            ],
        }
        prompt = (
            "You are analyzing openKylin Linux startup performance. "
            "Use only the structured evidence below. Do not invent unobserved services or timings. "
            "Explain the bottlenecks, risk-aware optimization priorities, and validation focus in Chinese.\n\n"
            + json.dumps(payload, ensure_ascii=False, indent=2)
        )
        return self.client.complete(prompt)
