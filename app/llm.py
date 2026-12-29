"""Requirement-to-capability adapter. OfflineMapper uses fixed keyword rules; it is deterministic and runs in tests.
BedrockMapper asks a Bedrock model to choose one label when REVIEW_MODEL_PROVIDER=bedrock. The Bedrock branch is
not exercised by the tests (no AWS credentials in CI). Either way the output is a suggestion for an architect."""

from __future__ import annotations

from typing import Protocol

from app.config import Settings

CAPABILITIES = ("runtime", "gateway", "memory", "identity", "observability")
CUSTOM = "custom"
KEYWORDS: dict[str, tuple[str, ...]] = {
    "runtime": ("runtime", "host", "deploy", "scale", "container", "serverless", "isolated"),
    "gateway": ("tool", "gateway", "api", "connector", "mcp"),
    "memory": ("remember", "recall", "memory", "history", "context", "persist", "preferences", "across sessions", "between sessions"),
    "identity": ("identity", "token", "oauth", "login", "auth", "sign-on", "sign-in", "permission", "credential"),
    "observability": ("trace", "metric", "monitor", "log", "dashboard", "alert", "latency"),
    CUSTOM: ("custom", "bespoke", "proprietary", "approval queue", "human review", "in-house", "workflow"),
}


class Mapper(Protocol):
    name: str

    def map(self, requirement: str) -> tuple[str, str]: ...


class OfflineMapper:
    name = "offline-keyword-rules-v1"

    def map(self, requirement: str) -> tuple[str, str]:
        text = requirement.lower()
        scores = {label: [w for w in words if w in text] for label, words in KEYWORDS.items()}
        best_label, best_hits = CUSTOM, []
        for label in CAPABILITIES + (CUSTOM,):  # ties resolve in this order
            if len(scores[label]) > len(best_hits):
                best_label, best_hits = label, scores[label]
        if not best_hits:
            return CUSTOM, "no AgentCore capability keyword matched; keep it in custom code"
        return best_label, "matched keywords: " + ", ".join(best_hits)


class BedrockMapper:  # pragma: no cover (needs AWS credentials)
    name = "bedrock"

    def __init__(self, settings: Settings) -> None:
        import boto3

        self._client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
        self._model_id = settings.bedrock_model_id

    def map(self, requirement: str) -> tuple[str, str]:
        resp = self._client.converse(
            modelId=self._model_id,
            messages=[{"role": "user", "content": [{"text": (
                f"Map this requirement to one label: {', '.join(CAPABILITIES + (CUSTOM,))}. "
                f"Reply with the label only.\n\n{requirement}")}]}],
            inferenceConfig={"maxTokens": 10, "temperature": 0},
        )
        label = resp["output"]["message"]["content"][0]["text"].strip().lower()
        label = label if label in CAPABILITIES + (CUSTOM,) else CUSTOM
        return label, "model suggestion"


def build_mapper(settings: Settings) -> Mapper:
    return BedrockMapper(settings) if settings.model_provider == "bedrock" else OfflineMapper()
