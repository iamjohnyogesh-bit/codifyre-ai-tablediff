"""Read two tables and compare them row by row on a key."""

from __future__ import annotations

import csv
import io
import json
import os
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

# Values that all mean "no value here". Compared as equal to each other so that
# a blank cell and a literal "null" are not reported as a change.
BLANKS = {"", "null", "none", "n/a", "na"}


class TableError(ValueError):
    """The input could not be read as a table."""


@dataclass
class Row:
    """One row, keyed by the key columns."""

    key: Tuple[str, ...]
    values: Dict[str, str]


@dataclass
class CellChange:
    """One column that differs inside a matched row."""

    column: str
    before: str
    after: str


@dataclass
class RowChange:
    """A row present in both tables whose values differ."""

    key: Tuple[str, ...]
    cells: List[CellChange]


@dataclass
class DiffResult:
    """Everything that changed between the two tables."""

    old_path: str
    new_path: str
    key_columns: List[str]
    columns: List[str]
    old_count: int
    new_count: int
    added: List[Row] = field(default_factory=list)
    removed: List[Row] = field(default_factory=list)
    changed: List[RowChange] = field(default_factory=list)
    unchanged: int = 0

    @property
    def cell_changes(self) -> int:
        return sum(len(change.cells) for change in self.changed)

    @property
    def has_changes(self) -> bool:
        return bool(self.added or self.removed or self.changed)

    def to_dict(self) -> Dict[str, object]:
        return {
            "old": {"path": self.old_path, "rows": self.old_count},
            "new": {"path": self.new_path, "rows": self.new_count},
            "key_columns": list(self.key_columns),
            "columns": list(self.columns),
            "counts": {
                "added": len(self.added),
                "removed": len(self.removed),
                "changed": len(self.changed),
                "cell_changes": self.cell_changes,
                "unchanged": self.unchanged,
            },
            "added": [_row_dict(row) for row in self.added],
            "removed": [_row_dict(row) for row in self.removed],
            "changed": [
                {"key": _key_dict(self.key_columns, change.key), "cells": [
                    {"column": cell.column, "before": cell.before, "after": cell.after}
                    for cell in change.cells
                ]}
                for change in self.changed
            ],
        }


def _row_dict(row: Row) -> Dict[str, str]:
    return dict(row.values)


def _key_dict(key_columns: Sequence[str], key: Sequence[str]) -> Dict[str, str]:
    return {column: value for column, value in zip(key_columns, key)}


def _stringify(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _read_text(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            return handle.read()
    except FileNotFoundError:
        raise TableError(f"{path}: file not found") from None
    except IsADirectoryError:
        raise TableError(f"{path}: is a directory") from None
    except UnicodeDecodeError:
        raise TableError(f"{path}: not valid UTF-8 text") from None


def _read_delimited(path: str, text: str) -> Tuple[List[str], List[Dict[str, str]]]:
    delimiter = "\t" if path.lower().endswith((".tsv", ".tab")) else ","
    if delimiter == ",":
        try:
            delimiter = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|").delimiter
        except csv.Error:
            pass
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    raw = [row for row in reader]
    if not raw:
        raise TableError(f"{path}: file is empty")
    header = [name.strip() for name in raw[0]]
    if not any(header):
        raise TableError(f"{path}: the header row is empty")
    records: List[Dict[str, str]] = []
    for number, row in enumerate(raw[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) > len(header):
            raise TableError(
                f"{path}: row {number} has {len(row)} cells but the header has {len(header)}"
            )
        padded = list(row) + [""] * (len(header) - len(row))
        records.append({name: value for name, value in zip(header, padded)})
    return header, records


def _read_json(path: str, text: str) -> Tuple[List[str], List[Dict[str, str]]]:
    stripped = text.strip()
    objects: List[object]
    if path.lower().endswith((".jsonl", ".ndjson")) or (
        stripped and stripped.splitlines()[0].lstrip().startswith("{") and "\n" in stripped
        and not stripped.startswith("[")
    ):
        objects = []
        for number, line in enumerate(stripped.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                objects.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise TableError(f"{path}: line {number} is not valid JSON ({exc.msg})") from None
    else:
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise TableError(f"{path}: not valid JSON ({exc.msg})") from None
        if isinstance(parsed, dict):
            parsed = [parsed]
        if not isinstance(parsed, list):
            raise TableError(f"{path}: expected a JSON array of objects")
        objects = parsed
    columns: List[str] = []
    records: List[Dict[str, str]] = []
    for index, item in enumerate(objects, start=1):
        if not isinstance(item, dict):
            raise TableError(f"{path}: item {index} is not a JSON object")
        record: Dict[str, str] = {}
        for name, value in item.items():
            if name not in columns:
                columns.append(str(name))
            record[str(name)] = _stringify(value)
        records.append(record)
    if not columns:
        raise TableError(f"{path}: no columns found")
    for record in records:
        for name in columns:
            record.setdefault(name, "")
    return columns, records


def read_table(path: str, key_columns: Sequence[str]) -> Tuple[List[str], List[Dict[str, str]]]:
    """Return (columns, records) for a csv, tsv, jsonl or json table."""

    text = _read_text(path)
    if not text.strip():
        raise TableError(f"{path}: file is empty")
    suffix = os.path.splitext(path.lower())[1]
    if suffix in (".json", ".jsonl", ".ndjson"):
        return _read_json(path, text)
    return _read_delimited(path, text)


def index_rows(
    path: str, columns: Sequence[str], records: Iterable[Dict[str, str]], key_columns: Sequence[str]
) -> Dict[Tuple[str, ...], Row]:
    """Index records by their key, refusing duplicates and missing key columns."""

    missing = [name for name in key_columns if name not in columns]
    if missing:
        raise TableError(f"{path}: key column(s) {', '.join(missing)} not in the header ({', '.join(columns)})")
    index: Dict[Tuple[str, ...], Row] = {}
    for record in records:
        key = tuple(record.get(name, "").strip() for name in key_columns)
        if key in index:
            shown = ", ".join(f"{name}={value}" for name, value in zip(key_columns, key))
            raise TableError(f"{path}: duplicate key ({shown}); keys must be unique")
        index[key] = Row(key=key, values={name: record.get(name, "") for name in columns})
    return index


def _as_number(text: str) -> Optional[float]:
    try:
        return float(text.strip())
    except (TypeError, ValueError):
        return None


def values_equal(before: str, after: str, tolerance: float = 0.0) -> bool:
    """Compare two cell values: exact text, numeric tolerance, blank equivalence."""

    left, right = before.strip(), after.strip()
    if left == right:
        return True
    if left.lower() in BLANKS and right.lower() in BLANKS:
        return True
    left_number, right_number = _as_number(left), _as_number(right)
    if left_number is not None and right_number is not None:
        if tolerance > 0:
            return abs(left_number - right_number) <= tolerance
        return left_number == right_number
    return False


def diff(
    old_path: str,
    new_path: str,
    key_columns: Sequence[str],
    ignore: Sequence[str] = (),
    tolerance: float = 0.0,
) -> DiffResult:
    """Compare two tables on their key columns."""

    keys = [name for name in key_columns if name]
    if not keys:
        raise TableError("at least one key column is required")
    old_columns, old_records = read_table(old_path, keys)
    new_columns, new_records = read_table(new_path, keys)
    columns = list(old_columns) + [name for name in new_columns if name not in old_columns]
    old_index = index_rows(old_path, old_columns, old_records, keys)
    new_index = index_rows(new_path, new_columns, new_records, keys)
    skipped = set(ignore) | set(keys)

    result = DiffResult(
        old_path=old_path,
        new_path=new_path,
        key_columns=keys,
        columns=columns,
        old_count=len(old_index),
        new_count=len(new_index),
    )

    for key, row in new_index.items():
        if key not in old_index:
            result.added.append(Row(key=key, values={name: row.values.get(name, "") for name in columns}))

    for key, row in old_index.items():
        if key not in new_index:
            result.removed.append(Row(key=key, values={name: row.values.get(name, "") for name in columns}))
            continue
        other = new_index[key]
        cells: List[CellChange] = []
        for name in columns:
            if name in skipped:
                continue
            before = row.values.get(name, "")
            after = other.values.get(name, "")
            if not values_equal(before, after, tolerance):
                cells.append(CellChange(column=name, before=before, after=after))
        if cells:
            result.changed.append(RowChange(key=key, cells=cells))
        else:
            result.unchanged += 1

    result.added.sort(key=lambda row: row.key)
    result.removed.sort(key=lambda row: row.key)
    result.changed.sort(key=lambda change: change.key)
    return result
