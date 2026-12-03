"""Local-only AI extensions for Harvey / Sellbird (Zero LLM Cost)."""

from sellbird.local_ai.policy import (
    PAID_SERVICES_DISABLED,
    OllamaUnavailableError,
    ZeroCostPolicyError,
    ZeroCostViolationError,
    assert_provider_allowed,
    enforce_zero_telemetry_env,
    validate_local_endpoint,
)

enforce_zero_telemetry_env()

__all__ = [
    "PAID_SERVICES_DISABLED",
    "OllamaUnavailableError",
    "ZeroCostPolicyError",
    "ZeroCostViolationError",
    "assert_provider_allowed",
    "enforce_zero_telemetry_env",
    "validate_local_endpoint",
]
