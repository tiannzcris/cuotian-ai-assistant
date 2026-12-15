"""Entry point for `python -m naitou`.

Usage:
    python -m naitou        -> launch the floating 3D orb + chat panel
    python -m naitou --cli  -> launch terminal text chat
"""

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="naitou", description="Naitou AI assistant")
    parser.add_argument("--cli", action="store_true", help="Run in terminal chat mode")
    args = parser.parse_args()

    if args.cli:
        from naitou.chat import main as run_cli
        run_cli()
    else:
        from naitou.ui import run_orb
        run_orb()


if __name__ == "__main__":
    main()
