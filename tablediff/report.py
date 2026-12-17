"""Render a DiffResult as text, JSON, markdown or a single-file HTML dashboard."""

from __future__ import annotations

import datetime as dt
import html
import json
from typing import Dict, List, Optional, Sequence

from . import __version__
from .diff import DiffResult, Row, RowChange

MAX_CELL = 48

_CSS = """
*{box-sizing:border-box}
body{margin:0}
.brand{display:flex;align-items:center;gap:12px}
.logo{display:flex;align-items:center;justify-content:center}
.spacer{flex:1}
.toggle{font-family:inherit}
.scroll{overflow-x:auto}
table{width:100%}
th,td{text-align:left}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.arrow{color:var(--secondary)}
.before{color:var(--secondary)}
.after{font-weight:500}

/* ---- Codifyre AI · craft pass ---------------------------------------------
   Light-first craft layer. Off-white canvas, flat white surfaces with no
   border and no shadow (separation is the surface step alone), one accent,
   Geist type with tracking that tightens as size grows, a 4/8/16/24/32/48
   spacing rhythm, pill controls, tabular numerals, visible focus.
   Codifyre name, logo and data stay as they are; only the craft changes.
   Appended after each dashboard's own CSS so it wins on equal specificity.
   -------------------------------------------------------------------------- */
:root{
  color-scheme:light;
  --canvas:#f6f6f4; --surface:#ffffff; --fill:#f0f0ee;
  --text:#0e0e0e; --secondary:#6b6b6b; --border:#e4e4e2;
  --accent:#fece00; --accent-ink:#0e0e0e; --accent-soft:rgba(254,206,0,.18);
  --ok:#1a7f37; --warn:#9a6700; --bad:#c02b1d;
  /* aliases: the dashboard CSS and markup already speak these names */
  --bg:var(--canvas); --panel:var(--surface); --panel2:var(--fill); --panel-2:var(--fill);
  --border-subtle:var(--border); --muted:var(--secondary);
  --high:#c02b1d; --medium:#9a6700; --low:#6b6b6b;
  --brand:var(--accent); --brand-2:var(--accent);
  --radius-card:24px; --radius-pill:999px; --radius-sm:12px;
  --space-1:4px; --space-2:8px; --space-3:16px; --space-4:24px; --space-5:32px; --space-6:48px;
  --shadow:none;
  --font-sans:"Geist",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --font-mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}
body.dark{
  color-scheme:dark;
  --canvas:#0e0e0e; --surface:#161616; --fill:#1e1e1c;
  --text:#f6f6f4; --secondary:#9b9b96; --border:#2a2a28;
  --accent:#fece00; --accent-ink:#0e0e0e; --accent-soft:rgba(254,206,0,.2);
  --ok:#5fbf7a; --warn:#e0b341; --bad:#f2726a;
  --high:#f2726a; --medium:#e0b341; --low:#9b9b96;
  --shadow:none;
}
html,body{background:var(--canvas);}
body{
  font-family:var(--font-sans); font-size:16px; line-height:24px; letter-spacing:-.16px;
  color:var(--text); -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility;
  transition:background-color .2s ease,color .2s ease;
}
.wrap{max-width:1200px; margin:0 auto; padding:0 20px 96px;}
/* top bar: one hairline, generous air */
.topbar{display:flex; align-items:center; gap:12px; padding:28px 0 24px; border-bottom:1px solid var(--border); margin-bottom:48px;}
.brand{gap:12px;}
.logo{width:36px; height:36px; border-radius:12px; background:var(--accent); color:var(--accent-ink);
  font-size:16px; font-weight:600; letter-spacing:-.03em; box-shadow:none;}
.brand-name{font-size:16px; line-height:24px; font-weight:500; letter-spacing:-.03em;}
.brand-sub{font-size:13px; line-height:20px; color:var(--secondary); letter-spacing:-.13px;}
/* controls: pill, quiet hover, visible focus */
.toggle,.btn,button.toggle{
  border:1px solid var(--border); background:var(--surface); color:var(--text);
  border-radius:var(--radius-pill); padding:8px 16px; font-size:14px; line-height:20px;
  font-weight:500; letter-spacing:-.14px; font-family:inherit; cursor:pointer;
  transition:background-color .18s ease,border-color .18s ease,color .18s ease;
}
.toggle:hover,.btn:hover{background:var(--fill); border-color:var(--border);}
:focus-visible{outline:2px solid var(--accent); outline-offset:2px; border-radius:12px;}
/* display and section type: weight 500, tracking tightens with size */
h1{font-size:clamp(2rem,4.4vw,3.25rem); line-height:1.05; font-weight:500; letter-spacing:-.04em; margin:0 0 12px;}
.sub{color:var(--secondary); font-size:16px; line-height:24px; letter-spacing:-.16px; margin:0 0 32px; font-variant-numeric:tabular-nums;}
section{margin-bottom:48px;}
section>h2,section h2{font-size:1.5rem; line-height:1.15; font-weight:500; letter-spacing:-.03em;
  text-transform:none; color:var(--text); margin:0 0 20px;}
h3{font-size:17px; line-height:24px; font-weight:500; letter-spacing:-.03em;}
a{color:inherit; text-decoration:underline; text-underline-offset:3px; text-decoration-thickness:1px;
  text-decoration-color:var(--border);}
a:hover{text-decoration-color:var(--text);}
/* stat cards: flat white on off-white, no border, no shadow */
.grid{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; margin-bottom:48px;}
@media (max-width:900px){.grid{grid-template-columns:repeat(2,minmax(0,1fr));}}
.card,.panel,.group,.issue,.day,.stat{
  background:var(--surface); border:none; border-radius:var(--radius-card); box-shadow:none;
}
.card{padding:24px 24px 22px;}
.card .k{font-size:11px; line-height:16px; font-weight:600; text-transform:uppercase; letter-spacing:.09em; color:var(--secondary);}
.card .v{font-size:2rem; line-height:1.1; font-weight:500; letter-spacing:-.03em; margin:12px 0 4px; font-variant-numeric:tabular-nums;}
.card .n{font-size:13px; line-height:20px; color:var(--secondary); letter-spacing:-.13px; overflow-wrap:anywhere;}
/* panels */
.panel{overflow:hidden; margin-bottom:16px;}
.panel h3{margin:0; padding:20px 24px; background:transparent; border-bottom:1px solid var(--border);
  display:flex; gap:12px; align-items:center; flex-wrap:wrap;}
.panel h3 .muted{color:var(--secondary); font-weight:400; font-size:13px; line-height:20px; letter-spacing:-.13px;}
/* tables: hairline rows, tabular figures, no vertical rules */
table{width:100%; border-collapse:collapse; font-size:14px; line-height:22px;}
th,td{text-align:left; padding:12px 24px; border-bottom:1px solid var(--border); white-space:nowrap;
  font-variant-numeric:tabular-nums;}
th{background:transparent; color:var(--secondary); font-size:11px; line-height:16px; font-weight:600;
  text-transform:uppercase; letter-spacing:.09em; border-bottom:1px solid var(--border);}
tbody tr{transition:background-color .15s ease;}
tbody tr:hover td{background:var(--fill);}
tbody tr:last-child td{border-bottom:none;}
.mono,code,pre{font-family:var(--font-mono);}
td.mono{font-size:13px; letter-spacing:-.1px;}
.note{padding:12px 24px; color:var(--secondary); font-size:13px; line-height:20px; letter-spacing:-.13px;
  border-top:1px solid var(--border);}
.panel>.note:first-child{border-top:none;}
.sample{border-top:1px solid var(--border);}
/* pills */
.tag,.badge,.chip{display:inline-flex; align-items:center; height:22px; padding:0 10px;
  border-radius:var(--radius-pill); border:none; background:var(--fill); color:var(--text);
  font-size:11px; line-height:16px; font-weight:500; letter-spacing:.02em; text-transform:none;}
.tag.pk{background:var(--accent); color:var(--accent-ink); font-weight:600; letter-spacing:.04em;}
.badge.high{background:rgba(192,43,29,.12); color:var(--high);}
.badge.medium{background:rgba(154,103,0,.12); color:var(--medium);}
.badge.low{background:var(--fill); color:var(--secondary);}
.chip{background:var(--fill); color:var(--text);}
.null{color:var(--secondary); font-style:normal;}
.scroll{overflow-x:auto;}
.track,.bar,.meter{border-radius:var(--radius-pill); background:var(--fill); overflow:hidden;}
.track>i,.bar>i,.meter>i{border-radius:var(--radius-pill);}
footer{border-top:1px solid var(--border); color:var(--secondary); font-size:13px; line-height:20px;
  letter-spacing:-.13px; padding-top:24px; margin-top:8px;}
.empty,.empty-state{color:var(--secondary); padding:24px;}
@media (max-width:640px){
  .wrap{padding:0 16px 64px;}
  .topbar{padding:20px 0 16px; margin-bottom:32px;}
  .grid{grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; margin-bottom:32px;}
  .card{padding:20px; border-radius:20px;}
  .card .v{font-size:1.65rem; margin:8px 0 2px;}
  .panel{border-radius:20px;}
  .panel h3{padding:16px;}
  th,td{padding:10px 16px;}
  .note{padding:10px 16px;}
  section{margin-bottom:32px;}
}
@media (prefers-reduced-motion:reduce){*{transition:none !important; animation:none !important;}}
"""

_JS = """
(function(){var KEY='codifyre-tablediff-theme';var btn=document.getElementById('theme-toggle');
try{if(window.localStorage.getItem(KEY)==='dark'){document.body.classList.add('dark');}}catch(e){}
function label(){btn.textContent=document.body.classList.contains('dark')?'Light mode':'Dark mode';}
label();
btn.addEventListener('click',function(){var dark=document.body.classList.toggle('dark');
try{window.localStorage.setItem(KEY,dark?'dark':'light');}catch(e){}label();});})();
"""


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _cell(value: str) -> str:
    text = value if value != "" else "(blank)"
    if len(text) > MAX_CELL:
        return text[: MAX_CELL - 1] + "\u2026"
    return text


def _key_label(result: DiffResult, key: Sequence[str]) -> str:
    return " ".join(f"{name}={value}" for name, value in zip(result.key_columns, key))


def _row_line(result: DiffResult, row: Row) -> str:
    parts = [_key_label(result, row.key)]
    for name in result.columns:
        if name in result.key_columns:
            continue
        parts.append(f"{name}={_cell(row.values.get(name, ''))}")
    return " | ".join(parts)


def _change_line(result: DiffResult, change: RowChange) -> str:
    parts = [_key_label(result, change.key)]
    for cell in change.cells:
        parts.append(f"{cell.column}: {_cell(cell.before)} -> {_cell(cell.after)}")
    return " | ".join(parts)


def _counts(result: DiffResult) -> str:
    return (
        f"+ {len(result.added)} added  - {len(result.removed)} removed  "
        f"~ {len(result.changed)} changed ({result.cell_changes} cells)  "
        f"= {result.unchanged} unchanged"
    )


def _limited(items: Sequence[object], limit: int) -> List[object]:
    if limit and limit > 0:
        return list(items[:limit])
    return list(items)


def render_text(result: DiffResult, limit: int = 20) -> str:
    lines = [f"tablediff {__version__}"]
    lines.append(f"old: {result.old_path} ({result.old_count} rows)")
    lines.append(f"new: {result.new_path} ({result.new_count} rows)")
    lines.append(f"key: {', '.join(result.key_columns)}")
    lines.append(_counts(result))
    if not result.has_changes:
        lines.append("")
        lines.append("no changes")
        return "\n".join(lines)
    if result.added:
        lines.append("")
        lines.append("added:")
        for row in _limited(result.added, limit):
            lines.append("  + " + _row_line(result, row))
        if limit and len(result.added) > limit:
            lines.append(f"  ... {len(result.added) - limit} more")
    if result.removed:
        lines.append("")
        lines.append("removed:")
        for row in _limited(result.removed, limit):
            lines.append("  - " + _row_line(result, row))
        if limit and len(result.removed) > limit:
            lines.append(f"  ... {len(result.removed) - limit} more")
    if result.changed:
        lines.append("")
        lines.append("changed:")
        for change in _limited(result.changed, limit):
            lines.append("  ~ " + _change_line(result, change))
        if limit and len(result.changed) > limit:
            lines.append(f"  ... {len(result.changed) - limit} more")
    return "\n".join(lines)


def render_json(result: DiffResult) -> str:
    payload = {"tool": "tablediff", "version": __version__}
    payload.update(result.to_dict())
    return json.dumps(payload, indent=2, ensure_ascii=False)


def render_markdown(result: DiffResult, limit: int = 20) -> str:
    lines = [f"# tablediff {__version__}", ""]
    lines.append(f"`{result.old_path}` ({result.old_count} rows) to `{result.new_path}` ({result.new_count} rows), key `{', '.join(result.key_columns)}`.")
    lines.append("")
    lines.append("| added | removed | changed | cells | unchanged |")
    lines.append("| ---: | ---: | ---: | ---: | ---: |")
    lines.append(
        f"| {len(result.added)} | {len(result.removed)} | {len(result.changed)} | "
        f"{result.cell_changes} | {result.unchanged} |"
    )
    if not result.has_changes:
        lines.append("")
        lines.append("No changes.")
        return "\n".join(lines)
    if result.changed:
        lines.append("")
        lines.append("## Changed cells")
        lines.append("")
        lines.append("| key | column | before | after |")
        lines.append("| --- | --- | --- | --- |")
        for change in _limited(result.changed, limit):
            key = _key_label(result, change.key)
            for cell in change.cells:
                lines.append(
                    f"| {key} | {cell.column} | {_cell(cell.before)} | {_cell(cell.after)} |"
                )
    for title, rows, sign in (("Added rows", result.added, "+"), ("Removed rows", result.removed, "-")):
        if not rows:
            continue
        lines.append("")
        lines.append(f"## {title}")
        lines.append("")
        for row in _limited(rows, limit):
            lines.append(f"- {sign} {_row_line(result, row)}")
    return "\n".join(lines)


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]], empty: str) -> str:
    if not rows:
        return f'<div class="note">{_esc(empty)}</div>'
    head = "".join(f"<th>{_esc(name)}</th>" for name in headers)
    body: List[str] = []
    for row in rows:
        cells = "".join(f"<td>{_esc(value)}</td>" for value in row)
        body.append(f"<tr>{cells}</tr>")
    return (
        '<div class="scroll sample"><table><thead><tr>'
        + head
        + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></div>"
    )


def build_html(result: DiffResult, generated_at: Optional[dt.datetime] = None) -> str:
    """Self-contained HTML dashboard: light by default, dark with a toggle."""

    stamp = generated_at or dt.datetime.now()
    cards = [
        ("Added", str(len(result.added)), "rows only in the new table"),
        ("Removed", str(len(result.removed)), "rows only in the old table"),
        ("Changed", str(len(result.changed)), f"{result.cell_changes} cells differ"),
        ("Unchanged", str(result.unchanged), "rows match on every column"),
        ("Columns", str(len(result.columns)), ", ".join(result.columns)),
    ]
    card_html = "".join(
        '<div class="card"><div class="k">'
        + _esc(k)
        + '</div><div class="v">'
        + _esc(v)
        + '</div><div class="n">'
        + _esc(n)
        + "</div></div>"
        for k, v, n in cards
    )

    change_rows: List[List[str]] = []
    for change in result.changed:
        key = _key_label(result, change.key)
        for cell in change.cells:
            change_rows.append([key, cell.column, _cell(cell.before), _cell(cell.after)])
    changed_panel = (
        '<div class="panel"><h3>Changed cells<span class="tag">'
        + _esc(str(result.cell_changes))
        + '</span></h3>'
        + _table(["key", "column", "before", "after"], change_rows, "No cell changed in a matched row.")
        + "</div>"
    )

    added_rows = [
        [_key_label(result, row.key)] + [_cell(row.values.get(name, "")) for name in result.columns]
        for row in result.added
    ]
    removed_rows = [
        [_key_label(result, row.key)] + [_cell(row.values.get(name, "")) for name in result.columns]
        for row in result.removed
    ]
    headers = ["key"] + list(result.columns)

    added_panel = (
        '<div class="panel"><h3>Added rows<span class="tag">'
        + _esc(str(len(result.added)))
        + "</span></h3>"
        + _table(headers, added_rows, "No row was added.")
        + "</div>"
    )
    removed_panel = (
        '<div class="panel"><h3>Removed rows<span class="tag">'
        + _esc(str(len(result.removed)))
        + "</span></h3>"
        + _table(headers, removed_rows, "No row was removed.")
        + "</div>"
    )

    head = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        "<title>tablediff - table diff</title>\n"
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400..800&display=swap" rel="stylesheet">\n'
        "<style>" + _CSS + "</style>\n</head>\n<body>\n"
    )
    body = (
        '<div class="wrap">'
        '<div class="topbar"><div class="brand"><div class="logo">C</div>'
        "<div><div class=\"brand-name\">Codifyre AI</div>"
        '<div class="brand-sub">tablediff ' + _esc(__version__) + "</div></div></div>"
        '<div class="spacer"></div>'
        '<button class="toggle" id="theme-toggle" type="button">Dark mode</button></div>'
        "<h1>Table diff</h1>"
        '<p class="sub">' + _esc(result.old_path) + " &rarr; " + _esc(result.new_path)
        + " &middot; key " + _esc(", ".join(result.key_columns))
        + " &middot; generated " + _esc(stamp.strftime("%Y-%m-%d %H:%M")) + "</p>"
        '<div class="grid">' + card_html + "</div>"
        "<section><h2>Changes</h2>" + changed_panel + added_panel + removed_panel + "</section>"
        "<footer>Built by Codifyre AI &middot; tablediff " + _esc(__version__)
        + " &middot; MIT licensed &middot; read-only: neither input file is modified.</footer>"
        "</div>"
    )
    return head + body + "\n<script>" + _JS + "</script>\n</body>\n</html>\n"
