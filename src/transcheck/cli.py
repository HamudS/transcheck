"""Command line interface."""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .checks import CHECKS, LANGUAGES, Report, check
from .loader import InputError, load_json_pair, load_table


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="transcheck",
        description="Find mistakes in Arabic, Amharic and English translations.",
    )
    parser.add_argument(
        "files",
        nargs="+",
        type=Path,
        metavar="FILE",
        help="one CSV or TSV table, or a source and a target JSON file",
    )
    parser.add_argument("--to", required=True, choices=LANGUAGES, help="language translated into")
    parser.add_argument(
        "--from", dest="source", default="en", choices=LANGUAGES, help="source language (en)"
    )
    parser.add_argument(
        "--ignore", action="append", default=[], choices=CHECKS, help="skip a check; repeatable"
    )
    parser.add_argument(
        "--fail-on",
        default="error",
        choices=("error", "warning", "never"),
        help="exit with code 1 when a finding is at least this serious (error)",
    )
    parser.add_argument("--format", default="text", choices=("text", "json"))
    parser.add_argument("--id-col", default="id")
    parser.add_argument("--source-col", default="source")
    parser.add_argument("--target-col", default="target")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def render_text(report: Report) -> str:
    lines = []
    previous = None
    for finding in report.findings:
        if finding.id != previous:
            lines.append(finding.id)
            previous = finding.id
        lines.append(f"  {finding.severity:<7}  {finding.check:<12}  {finding.message}")
    if lines:
        lines.append("")
    lines.append(
        f"{_count(report.errors, 'error')}, {_count(report.warnings, 'warning')}. "
        f"{report.clean} of {_count(report.segments, 'text')} clean."
    )
    return "\n".join(lines)


def render_json(report: Report) -> str:
    data = {
        "source_lang": report.source_lang,
        "target_lang": report.target_lang,
        "segments": report.segments,
        "clean": report.clean,
        "errors": report.errors,
        "warnings": report.warnings,
        "findings": [asdict(finding) for finding in report.findings],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.source == args.to:
        parser.error("--from and --to are the same language")
    # Windows consoles may not default to UTF-8, which Arabic and Amharic need.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    are_json = [path.suffix.lower() == ".json" for path in args.files]
    try:
        if len(args.files) == 1 and not are_json[0]:
            segments = load_table(args.files[0], args.id_col, args.source_col, args.target_col)
        elif len(args.files) == 2 and all(are_json):
            segments = load_json_pair(*args.files)
        else:
            parser.error("give one CSV or TSV table, or a source and a target JSON file")
    except InputError as error:
        print(f"transcheck: {error}", file=sys.stderr)
        return 2

    report = check(segments, args.to, args.source, args.ignore)
    print(render_json(report) if args.format == "json" else render_text(report))
    failed = {
        "error": report.errors > 0,
        "warning": bool(report.findings),
        "never": False,
    }[args.fail_on]
    return int(failed)
