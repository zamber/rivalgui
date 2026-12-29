"""Entry point for ``rivalgui``."""

from __future__ import annotations

import argparse
import os

from .app import build_app


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Local Gradio GUI for rivalcfg")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Port to listen on")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser")
    args = parser.parse_args(argv)
    demo = build_app()
    demo.launch(
        server_name=args.host,
        server_port=args.port,
        inbrowser=not args.no_browser and not os.environ.get("RIVALGUI_NO_BROWSER"),
    )


if __name__ == "__main__":
    main()
