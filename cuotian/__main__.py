"""Entry point for `python -m cuotian`.

Usage:
    python -m cuotian        -> launch the floating 3D orb + chat panel
    python -m cuotian --cli  -> launch terminal text chat
"""

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="cuotian", description="Cuotian AI assistant")
    parser.add_argument("--cli", action="store_true", help="Run in terminal chat mode")
    args = parser.parse_args()

    if args.cli:
        from cuotian.chat import main as run_cli
        run_cli()
    else:
        from cuotian.ui import run_orb
        run_orb()


if __name__ == "__main__":
    main()
