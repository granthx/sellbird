"""The old ``harvey`` command: says it moved, then runs ``sellbird``."""

import sys
from pathlib import Path

from harvey import NOTICE


def _find_sellbird():
    """An editable install made before the rename only maps the ``harvey``
    package, so after a plain ``git pull`` Python can't see ``sellbird``
    until ``pip install -e .`` runs again. It sits next to this package in
    the same checkout, so point Python at the checkout."""
    try:
        import sellbird  # noqa: F401
    except ModuleNotFoundError:
        checkout = Path(__file__).resolve().parent.parent
        if (checkout / "sellbird" / "__init__.py").is_file():
            sys.path.insert(0, str(checkout))


def main():
    _find_sellbird()
    if len(sys.argv) > 1 and sys.argv[1] == "local":
        import uvicorn
        from sellbird.local_ai.policy import enforce_zero_telemetry_env

        enforce_zero_telemetry_env()
        host = "127.0.0.1"
        port = 8000
        print(f"Starting Harvey Local Multi-Product AI Sales Agent at http://{host}:{port}")
        uvicorn.run("sellbird.local_ai.api:app", host=host, port=port, log_level="info")
        return 0
    print(NOTICE, file=sys.stderr)
    from sellbird.cli import main as sellbird_main
    sys.argv[0] = "sellbird"
    return sellbird_main()
