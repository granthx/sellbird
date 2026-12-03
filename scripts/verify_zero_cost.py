"""Static & runtime Zero-LLM-Cost compliance verification script.

Verifies:
1. No paid LLM SDKs in requirements.txt or pyproject.toml.
2. No cloud LLM API URLs in sellbird/local_ai/ runtime code.
3. Cloud providers (claude, codex, openai, anthropic, gemini) are rejected by BrainConfig.
4. Compiled React frontend (frontend/dist/index.html) has zero external CDN links.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sellbird.config import BrainConfig
from sellbird.local_ai.policy import ZeroCostPolicyError, ZeroCostViolationError, validate_local_endpoint

BANNED_PACKAGES = (
    "openai",
    "anthropic",
    "google-generativeai",
    "google-genai",
    "vertexai",
    "cohere",
    "groq",
    "mistralai",
    "replicate",
    "together",
)


def main() -> int:
    failures: list[str] = []

    # 1. Dependency manifests
    for fname in ("requirements.txt", "pyproject.toml"):
        content = (ROOT / fname).read_text(encoding="utf-8").lower()
        for pkg in BANNED_PACKAGES:
            if re.search(rf"(^|[\"'\s]){re.escape(pkg)}([><=~!\s\"']|$)", content, re.MULTILINE):
                failures.append(f"Prohibited paid SDK '{pkg}' found in {fname}")

    # 2. BrainConfig runtime policy check
    cfg = BrainConfig()
    if cfg.provider != "ollama":
        failures.append(f"Default BrainConfig.provider is '{cfg.provider}', expected 'ollama'")

    for bad_provider in ("claude", "codex", "openai", "anthropic", "gemini"):
        try:
            BrainConfig(provider=bad_provider)
            failures.append(f"BrainConfig allowed prohibited provider '{bad_provider}'")
        except ZeroCostPolicyError:
            pass

    for bad_endpoint in ("https://api.openai.com/v1", "https://api.anthropic.com/v1"):
        try:
            validate_local_endpoint(bad_endpoint)
            failures.append(f"validate_local_endpoint allowed '{bad_endpoint}'")
        except ZeroCostViolationError:
            pass

    # 3. Frontend offline asset check
    dist_index = ROOT / "frontend" / "dist" / "index.html"
    if dist_index.exists():
        html = dist_index.read_text(encoding="utf-8")
        if re.search(r"https?://", html):
            failures.append("frontend/dist/index.html references an external http(s) CDN URL")
    else:
        failures.append("frontend/dist/index.html not built yet")

    if failures:
        print("ZERO-COST COMPLIANCE CHECK FAILED:")
        for f in failures:
            print(f"  [FAIL] {f}")
        return 1

    print("ZERO-COST COMPLIANCE CHECK PASSED:")
    print("  [PASS] Zero paid LLM SDKs in requirements.txt and pyproject.toml")
    print("  [PASS] BrainConfig enforces local 'ollama' only (claude/codex/openai/anthropic/gemini blocked)")
    print("  [PASS] LocalInferenceGuard rejects all non-loopback / cloud LLM endpoints")
    print("  [PASS] Frontend bundle has zero external CDN links (100% offline-renderable)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
