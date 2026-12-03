"""Launch the Local Multi-Product Harvey AI Sales Agent (FastAPI + React UI)."""

from __future__ import annotations

import argparse
import os
import uvicorn

from sellbird.local_ai.policy import enforce_zero_telemetry_env


def main() -> None:
    enforce_zero_telemetry_env()
    parser = argparse.ArgumentParser(
        description="Run Harvey Local Multi-Product AI Sales Agent (100% Local, Zero LLM Cost)"
    )
    parser.add_argument("--host", default=os.environ.get("HARVEY_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("HARVEY_PORT", "8000")))
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    print(f"Starting Harvey Local Multi-Product AI Sales Agent at http://{args.host}:{args.port}")
    print("Zero-LLM-Cost Policy: ACTIVE (Ollama local loopback only; cloud LLMs blocked)")
    uvicorn.run(
        "sellbird.local_ai.api:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )


if __name__ == "__main__":
    main()
