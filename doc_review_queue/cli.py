"""Command-line interface. Reading reports never updates the review baseline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import QueueError, acknowledge, collect, load_config
from .render import render_json, render_markdown, render_text, single_line


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="doc-review-queue",
        description="Track which source changes still need a human translation review.",
    )
    result.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = result.add_subparsers(dest="command", required=True)

    status = commands.add_parser(
        "status",
        help="Read the queue without updating checkpoints",
        description="Report source changes. A matching source does not verify the translation.",
        epilog="Exit 0 for a report, 1 for pending reviews with --check, 2 for errors.",
    )
    status.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    diffs = status.add_mutually_exclusive_group()
    diffs.add_argument("--diff", action="store_true", help="Include source diffs in text output")
    diffs.add_argument("--no-diff", action="store_true", help="Omit diffs (default for text)")
    status.add_argument("--check", action="store_true", help="Exit 1 when a document needs review")

    ack = commands.add_parser(
        "ack",
        help="Record that you reviewed explicitly named documents",
        description="Review each source and translation first. Only the state file is updated.",
        epilog="Example: doc-review-queue ack guide.md setup/install.mdx",
    )
    ack.add_argument("paths", nargs="+", help="Exact paths from status, relative to the source directory")
    for command in (status, ack):
        command.add_argument(
            "--config", type=Path, default=Path("doc-review.toml"), metavar="PATH",
            help="TOML configuration (default: %(default)s in the current directory)",
        )
    return result


def main(argv: list[str] | None = None) -> int:
    # Windows pipes can default to a legacy code page. An unencodable file name
    # must not turn a successful state change into a misleading exit code 2.
    if sys.stdout is sys.__stdout__ and hasattr(sys.stdout, "reconfigure"):
        if sys.stdout.isatty():
            sys.stdout.reconfigure(errors="backslashreplace")
        else:
            sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    arguments = parser().parse_args(argv)
    try:
        config = load_config(arguments.config)
        if arguments.command == "ack":
            paths = acknowledge(config, arguments.paths)
            for path in paths:
                safe_path = single_line(path)
                print(f"Acknowledged: {safe_path}")
            state = config.state.relative_to(config.root).as_posix()
            print(f"Updated only these checkpoints in {single_line(state)}.")
            return 0

        include_diff = not arguments.no_diff and (arguments.diff or arguments.format != "text")
        report = collect(config, include_diff=include_diff)
        renderer = {
            "text": render_text,
            "markdown": render_markdown,
            "json": render_json,
        }[arguments.format]
        sys.stdout.write(renderer(report, include_diff=include_diff))
        return 1 if arguments.check and report["summary"]["needs_review"] else 0
    except (QueueError, OSError, UnicodeError) as error:
        print(f"doc-review-queue: {single_line(str(error))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
