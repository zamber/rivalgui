"""Entry point for ``rivalgui``."""

from __future__ import annotations

import argparse
import os

from . import __version__
from .adapter import RivalcfgClient
from .app import build_app
from .invoker import build_invoker


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="rivalgui",
        description="Local Gradio GUI for rivalcfg",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Port to listen on")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser")
    rivalcfg_group = parser.add_mutually_exclusive_group()
    rivalcfg_group.add_argument(
        "--rivalcfg-command",
        "--rivalcfg",
        dest="rivalcfg_command",
        default=None,
        help=(
            "Command used to invoke rivalcfg, e.g. 'rivalcfg' or "
            "'python3 -m rivalcfg' (default: $RIVALCFG_COMMAND, $RIVALCFG_BIN or 'rivalcfg')"
        ),
    )
    rivalcfg_group.add_argument(
        "--rivalcfg-module",
        dest="rivalcfg_module",
        default=None,
        help="Invoke rivalcfg as a Python module with this interpreter (e.g. 'rivalcfg')",
    )
    args = parser.parse_args(argv)
    try:
        invoker = build_invoker(
            command=args.rivalcfg_command,
            module=args.rivalcfg_module,
        )
    except ValueError as exc:
        parser.error(str(exc))
    demo = build_app(RivalcfgClient(invoker=invoker))
    demo.launch(
        server_name=args.host,
        server_port=args.port,
        inbrowser=not args.no_browser and not os.environ.get("RIVALGUI_NO_BROWSER"),
    )


if __name__ == "__main__":
    main()
