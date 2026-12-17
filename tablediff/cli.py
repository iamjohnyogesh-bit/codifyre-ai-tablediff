"""Command line entry point for tablediff."""

from __future__ import annotations

import argparse
import sys
from typing import Optional, Sequence

from . import __version__
from .diff import TableError, diff
from .report import build_html, render_json, render_markdown, render_text

PROG = "tablediff"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Keyed diff between two tables: rows added, removed, and cells changed.",
        epilog="Example: tablediff examples/customers_old.csv examples/customers_new.csv --key id",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument("old", help="baseline table (csv, tsv, jsonl or json)")
    parser.add_argument("new", help="updated table")
    parser.add_argument("--key", action="append", default=None, metavar="COLUMN",
                        help="key column; repeat for a composite key (required)")
    parser.add_argument("--ignore", action="append", default=[], metavar="COLUMN",
                        help="column to leave out of the comparison; repeatable")
    parser.add_argument("--tolerance", type=float, default=0.0, metavar="N",
                        help="numeric difference treated as equal (default 0)")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text",
                        help="report format on stdout (default text)")
    parser.add_argument("--html", dest="html_path", default=None, metavar="FILE",
                        help="also write a single-file HTML dashboard")
    parser.add_argument("--limit", type=int, default=20, metavar="N",
                        help="rows shown per section in text and markdown (default 20, 0 = all)")
    parser.add_argument("--fail-on-changes", action="store_true",
                        help="exit 1 when anything differs, for CI")
    parser.add_argument("--quiet", action="store_true", help="print nothing on success")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    if not args.key:
        parser.error("--key is required")
    if args.tolerance < 0:
        print("error: --tolerance cannot be negative", file=sys.stderr)
        return 2
    if args.limit < 0:
        print("error: --limit cannot be negative", file=sys.stderr)
        return 2

    try:
        result = diff(args.old, args.new, args.key, ignore=args.ignore, tolerance=args.tolerance)
    except (TableError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not args.quiet:
        if args.format == "json":
            print(render_json(result))
        elif args.format == "markdown":
            print(render_markdown(result, limit=args.limit))
        else:
            print(render_text(result, limit=args.limit))

    if args.html_path:
        try:
            with open(args.html_path, "w", encoding="utf-8") as handle:
                handle.write(build_html(result))
        except OSError as exc:
            print(f"error: cannot write {args.html_path}: {exc}", file=sys.stderr)
            return 2
        print(f"wrote {args.html_path}", file=sys.stderr)

    return 1 if (args.fail_on_changes and result.has_changes) else 0
