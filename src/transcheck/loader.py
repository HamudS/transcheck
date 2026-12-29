"""Read translations from a CSV or TSV table, or from a pair of JSON files."""

import csv
import io
import json
from pathlib import Path

from .checks import Segment


class InputError(Exception):
    """The input cannot be read. The message is meant for the user."""


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise InputError(f"cannot read {path}: {error.strerror}") from error
    except UnicodeDecodeError as error:
        raise InputError(f"{path} is not UTF-8. Save it as UTF-8 and try again.") from error


def load_table(
    path: str | Path,
    id_col: str = "id",
    source_col: str = "source",
    target_col: str = "target",
) -> list[Segment]:
    """Load one segment per row. Without an id column, rows are named by number."""
    path = Path(path)
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    reader = csv.DictReader(io.StringIO(_read(path)), delimiter=delimiter)
    columns = reader.fieldnames or []
    for column in (source_col, target_col):
        if column not in columns:
            found = ", ".join(columns) or "none"
            raise InputError(f"{path} has no column {column!r}. Columns found: {found}")

    segments, seen = [], set()
    for number, row in enumerate(reader, start=1):
        id_ = (row.get(id_col) or "").strip() or f"row {number}"
        if id_ in seen:
            raise InputError(f"{path} uses the id {id_!r} more than once")
        seen.add(id_)
        segments.append(Segment(id_, row[source_col] or "", row[target_col] or ""))
    return segments


def _flatten(value: object, prefix: str = "") -> dict[str, str]:
    if isinstance(value, dict):
        children = value.items()
    elif isinstance(value, list):
        children = enumerate(value)
    elif isinstance(value, str):
        return {prefix: value}
    elif value is None:
        return {prefix: ""}
    else:
        return {}  # numbers and booleans are settings, not text
    flat = {}
    for key, child in children:
        flat.update(_flatten(child, f"{prefix}.{key}" if prefix else str(key)))
    return flat


def load_json_pair(source: str | Path, target: str | Path) -> list[Segment]:
    """Load two JSON files with the same keys, the usual layout for app translations."""
    texts = []
    for path in (Path(source), Path(target)):
        try:
            data = json.loads(_read(path))
        except json.JSONDecodeError as error:
            raise InputError(f"{path} is not valid JSON: {error}") from error
        if not isinstance(data, dict):
            raise InputError(f"{path} should hold a JSON object of keys and texts")
        texts.append(_flatten(data))
    before, after = texts
    keys = [*before, *(key for key in after if key not in before)]
    return [Segment(key, before.get(key, ""), after.get(key, "")) for key in keys]
