# tablediff

**Codifyre AI** · keyed diff between two tables, in one command.

`tablediff` compares two CSV, TSV, JSONL or JSON tables on a key you choose and
tells you exactly what changed: rows added, rows removed, and every cell that
differs inside a row that exists in both. It is built for the moment before a
data import, after an export, or when someone asks "what actually changed in
this file?"

Pure Python standard library. No dependencies, no database, no upload.

## Quickstart

```bash
git clone https://github.com/iamjohnyogesh-bit/codifyre-ai-tablediff.git
cd codifyre-ai-tablediff

python3 -m tablediff examples/customers_old.csv examples/customers_new.csv --key id --ignore updated_at
```

Real output:

```
tablediff 0.1.0
old: examples/customers_old.csv (4 rows)
new: examples/customers_new.csv (4 rows)
key: id
+ 1 added  - 1 removed  ~ 1 changed (2 cells)  = 2 unchanged

added:
  + id=5 | name=Margaret Hamilton | plan=team | seats=8 | mrr=560.00 | updated_at=2026-12-16

removed:
  - id=4 | name=Katherine Johnson | plan=starter | seats=2 | mrr=38.00 | updated_at=2026-12-03

changed:
  ~ id=2 | plan: pro -> team | mrr: 245.00 -> 345.00
```

Add an HTML dashboard for people who will not read a terminal:

```bash
python3 -m tablediff examples/customers_old.csv examples/customers_new.csv \
  --key id --ignore updated_at --html report.html
```

`report.html` is one file: summary cards for added, removed, changed, unchanged
and columns, then the changed cells and the added and removed rows. Light by
default with a dark toggle remembered in `localStorage` inside a `try/catch`.
All CSS and JavaScript is inline; the only external request is the Geist font
from Google Fonts, which falls back to the system sans stack offline.

## What it compares

- **Formats**: `.csv` and `.tsv` (delimiter sniffed), `.jsonl` / `.ndjson`
  (one object per line), `.json` (an array of objects).
- **Keys**: `--key id`, or repeat it for a composite key: `--key region --key id`.
  Keys must be unique in each file; a duplicate key is an error, not a guess.
- **Values**: exact text first, then numbers compared as numbers so `10.0` and
  `10.00` are not a change. `--tolerance 0.01` forgives float noise.
  Blank-ish values (`""`, `null`, `none`, `n/a`, `na`) are treated as equal.
- **Ignored columns**: `--ignore updated_at` keeps timestamp churn out of the diff.
- **New columns**: a column present only in the new table shows up as a change on
  every matched row, so a schema drift is visible instead of silent.

## Options

| Option | What it does |
| --- | --- |
| `--key COLUMN` | key column, repeatable for a composite key (required) |
| `--ignore COLUMN` | leave a column out of the comparison, repeatable |
| `--tolerance N` | numeric difference treated as equal (default `0`) |
| `--format text\|json\|markdown` | report on stdout (default `text`) |
| `--html FILE` | also write the single-file HTML dashboard |
| `--limit N` | rows shown per section in text and markdown (default 20, `0` = all) |
| `--fail-on-changes` | exit `1` when anything differs, for CI |
| `--quiet` | print nothing on success |

Exit codes: `0` compared (with or without differences), `1` differences found
and `--fail-on-changes` was passed, `2` the input could not be read or an
argument was invalid.

## Use it in CI

```bash
python3 -m tablediff fixtures/expected.csv fixtures/actual.csv --key id --fail-on-changes
```

The step fails only when the data moved, and the text report says what moved.

## Install

```bash
python3 -m pip install -e .
tablediff examples/customers_old.csv examples/customers_new.csv --key id
```

Python 3.9 or newer.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

42 tests cover reading each format, composite keys, numeric tolerance, blank
equivalence, new columns, duplicate keys, ragged rows, empty files, the three
report formats, the HTML dashboard and every CLI exit code.

## License

MIT, Copyright (c) 2026 Yogesh Ramasubbu. See [LICENSE](LICENSE).

Built by [Codifyre AI](https://github.com/iamjohnyogesh-bit).
