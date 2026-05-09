"""Command-line entry point for fgt-config-diff."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .differ import diff
from .formatter import format_html, format_json, format_text
from .parser import ParseError, parse_file


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="fgt-config-diff",
        description=(
            "Diff two FortiGate configuration files and report what was "
            "added, removed, or modified."
        ),
    )
    p.add_argument("before", type=Path, help="path to the 'before' config file")
    p.add_argument("after", type=Path, help="path to the 'after' config file")
    p.add_argument(
        "-f",
        "--format",
        choices=("text", "json", "html"),
        default="text",
        help="output format (default: text)",
    )
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        help="write output to this file instead of stdout",
    )
    p.add_argument(
        "--only",
        metavar="SECTION_PREFIX",
        help="restrict diff to top-level sections starting with this prefix "
        "(e.g. 'firewall', 'system')",
    )
    p.add_argument(
        "--no-color",
        action="store_true",
        help="disable ANSI colour in text output",
    )
    p.add_argument(
        "-V", "--version", action="version", version=f"%(prog)s {__version__}"
    )
    return p


def main(argv: Optional[List[str]] = None) -> int:
    """Return code: 0 = identical, 1 = differences found, 2 = parse error."""
    args = _build_parser().parse_args(argv)

    try:
        before = parse_file(args.before)
        after = parse_file(args.after)
    except ParseError as e:
        print(f"parse error: {e}", file=sys.stderr)
        return 2
    except FileNotFoundError as e:
        print(f"file not found: {e.filename}", file=sys.stderr)
        return 2

    entries = diff(before, after, only=args.only)

    if args.format == "json":
        out = format_json(entries)
    elif args.format == "html":
        title = f"{args.before.name} → {args.after.name}"
        out = format_html(entries, title=title)
    else:
        use_color = not args.no_color and sys.stdout.isatty() and not args.output
        out = format_text(entries, color=use_color)

    if args.output:
        args.output.write_text(out, encoding="utf-8")
    else:
        # Avoid a trailing blank line for json; text/html already manage their own.
        if args.format == "json":
            print(out)
        else:
            sys.stdout.write(out)
            if not out.endswith("\n"):
                sys.stdout.write("\n")

    return 0 if not entries else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
