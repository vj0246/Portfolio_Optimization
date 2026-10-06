"""Command line entry point: python -m portopt.cli <command>."""

from __future__ import annotations

import argparse
import logging

from portopt.config import load_prereg


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="portopt")
    parser.add_argument(
        "command",
        choices=[
            "fetch",
            "validate",
            "panel",
            "dev",
            "validation",
            "holdout",
            "extras",
            "hedging",
            "report",
        ],
    )
    parser.add_argument("--force", action="store_true", help="re-run holdout (log in decisions.md)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = load_prereg()
    if args.command == "fetch":
        from portopt.data.fetch import fetch_all

        fetch_all(p)
    elif args.command == "panel":
        from portopt.data.panel import build_panel

        build_panel(p, save=True)
    elif args.command == "validate":
        from portopt.data.validate import write_report

        write_report(p)
    elif args.command == "report":
        from portopt.report import build

        print(build(p))
    elif args.command == "hedging":
        from portopt.hedging.study import stage_hedging

        stage_hedging(p)
    else:
        from portopt import research

        if args.command == "holdout":
            research.stage_holdout(p, force=args.force)
        else:
            getattr(research, f"stage_{args.command}")(p)


if __name__ == "__main__":
    main()
