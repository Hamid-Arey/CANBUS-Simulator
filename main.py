"""Run the simulator from a checkout."""

import sys


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or newer is required.")
    try:
        from simulator.cli import main
    except ModuleNotFoundError as exc:
        sys.exit(
            f"Missing module {exc.name}. Install dependencies with "
            "python -m pip install -r requirements.txt."
        )
    sys.exit(main())
