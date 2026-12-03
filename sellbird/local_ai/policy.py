"""Zero-cost & local-only inference policy guardrails.

Enforces the non-negotiable zero-LLM-cost constraint:
- No OpenAI, Anthropic, Claude Code, Codex, Gemini, or any paid/cloud LLM API.
- No silent cloud fallback when local inference fails.
- No paid prospecting or enrichment APIs.
- All model inference endpoints must resolve to local loopback (or explicitly
  opted-in self-hosted RFC1918 LAN hardware).
"""

from __future__ import annotations

import ipaddress
import os
from urllib.parse import urlparse

PAID_SERVICES_DISABLED = True

ALLOWED_PROVIDERS = frozenset({"ollama"})

PROHIBITED_PROVIDERS = frozenset({
    "claude",
    "codex",
    "openai",
    "anthropic",
    "gemini",
    "google",
    "vertex",
    "bedrock",
    "azure",
    "groq",
    "together",
    "openrouter",
    "cohere",
    "mistral",
    "deepseek_api",
    "perplexity",
    "replicate",
    "fireworks",
    "anyscale",
    "huggingface_inference",
})

PROHIBITED_HOST_SUBSTRINGS = (
    "openai.com",
    "anthropic.com",
    "claude.ai",
    "googleapis.com",
    "gemini",
    "azure.com",
    "amazonaws.com",
    "bedrock",
    "openrouter.ai",
    "groq.com",
    "together.xyz",
    "cohere.ai",
    "cohere.com",
    "mistral.ai",
    "replicate.com",
    "perplexity.ai",
    "fireworks.ai",
    "huggingface.co",
    "instantly.ai",
    "dataforseo.com",
    "apollo.io",
    "hunter.io",
    "clearbit.com",
    "precleared",
    "trulyinbox",
)

LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class ZeroCostPolicyError(RuntimeError):
    """Raised when a prohibited cloud LLM or paid service is requested."""


class ZeroCostViolationError(ZeroCostPolicyError):
    """Raised when an inference request targets a non-local endpoint."""


class OllamaUnavailableError(RuntimeError):
    """Raised when local Ollama cannot be reached or lacks the required model."""

    def __init__(self, message: str, recovery_hint: str = "Start Ollama with 'ollama serve'"):
        super().__init__(message)
        self.recovery_hint = recovery_hint


def enforce_zero_telemetry_env() -> None:
    """Disable any optional LangChain / LangSmith / HuggingFace cloud telemetry."""
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_ENDPOINT"] = ""
    os.environ["ANONYMIZED_TELEMETRY"] = "false"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["DO_NOT_TRACK"] = "1"


def assert_provider_allowed(provider: str) -> str:
    """Ensure only the local Ollama provider can be activated."""
    normalized = (provider or "").strip().lower()
    if normalized not in ALLOWED_PROVIDERS:
        raise ZeroCostPolicyError(
            f"Provider '{provider}' is blocked by the Zero-LLM-Cost policy. "
            f"Only local 'ollama' inference is permitted; cloud LLM providers "
            f"and paid subscriptions (Claude, Codex, OpenAI, Anthropic, Gemini) "
            f"are permanently disabled."
        )
    return normalized


def validate_local_endpoint(url: str) -> str:
    """Validate that an inference base URL points strictly to local hardware.

    Allows loopback (127.0.0.1, localhost, ::1) by default, and private RFC1918
    self-hosted LAN IPs only if HARVEY_ALLOW_LAN_OLLAMA=1 is explicitly set.
    Rejects every public or cloud hostname with ZeroCostViolationError.
    """
    raw = (url or "").strip()
    if not raw:
        raise ZeroCostViolationError("Inference endpoint URL cannot be empty.")

    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        raise ZeroCostViolationError(
            f"Invalid inference endpoint scheme '{parsed.scheme}' in '{raw}'."
        )

    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ZeroCostViolationError(f"Missing hostname in inference endpoint '{raw}'.")

    for banned in PROHIBITED_HOST_SUBSTRINGS:
        if banned in host:
            raise ZeroCostViolationError(
                f"Blocked outbound cloud/paid host '{host}'. "
                "Zero-LLM-Cost policy permits local Ollama endpoints only."
            )

    if host in LOOPBACK_HOSTS:
        return raw.rstrip("/")

    # Optional self-hosted LAN hardware (must be private RFC1918 IP + explicit opt-in)
    allow_lan = os.environ.get("HARVEY_ALLOW_LAN_OLLAMA", "0").strip() in ("1", "true", "yes")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_loopback:
            return raw.rstrip("/")
        if allow_lan and ip.is_private:
            return raw.rstrip("/")
    except ValueError:
        pass

    raise ZeroCostViolationError(
        f"Endpoint '{raw}' is not a local loopback address. "
        "Set OLLAMA_BASE_URL to http://127.0.0.1:11434 (or set "
        "HARVEY_ALLOW_LAN_OLLAMA=1 for a private self-hosted LAN IP)."
    )
