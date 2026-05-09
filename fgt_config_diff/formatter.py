"""Render a list of :class:`DiffEntry` records in human or machine formats."""

from __future__ import annotations

import json
from html import escape
from typing import Iterable, List, Sequence

from .differ import DiffEntry, DiffKind


# ---------------------------------------------------------------------- helpers


def _join_value(value: Sequence[str]) -> str:
    return " ".join(value)


def _path_label(entry: DiffEntry) -> str:
    return " > ".join(entry.path) if entry.path else "(root)"


# ----------------------------------------------------------------------- text


_KIND_GLYPH = {
    DiffKind.ADDED: "+",
    DiffKind.REMOVED: "-",
    DiffKind.MODIFIED: "~",
}


def format_text(entries: Iterable[DiffEntry], *, color: bool = False) -> str:
    """Render the diff as a tree-like text block.

    When *color* is True, ANSI escapes are added around each entry header so
    the CLI shows additions in green, removals in red, and modifications in
    yellow on a TTY.
    """
    GREEN = "\x1b[32m" if color else ""
    RED = "\x1b[31m" if color else ""
    YELLOW = "\x1b[33m" if color else ""
    RESET = "\x1b[0m" if color else ""

    color_for = {
        DiffKind.ADDED: GREEN,
        DiffKind.REMOVED: RED,
        DiffKind.MODIFIED: YELLOW,
    }

    out: List[str] = []
    for e in entries:
        glyph = _KIND_GLYPH[e.kind]
        col = color_for[e.kind]
        header = f"{col}{glyph} {e.node_kind} {_path_label(e)}{RESET}"
        out.append(header)
        if e.kind is DiffKind.MODIFIED:
            for fname, before, after in e.field_changes:
                if before is None:
                    out.append(f"    {GREEN}+ {fname}: {_join_value(after or ())}{RESET}")
                elif after is None:
                    out.append(
                        f"    {RED}- {fname}: {_join_value(before)}{RESET}"
                    )
                else:
                    out.append(
                        f"    {YELLOW}~ {fname}: {_join_value(before)} -> {_join_value(after)}{RESET}"
                    )
            for r in e.raw_removed:
                out.append(f"    {RED}- {r}{RESET}")
            for r in e.raw_added:
                out.append(f"    {GREEN}+ {r}{RESET}")
        elif e.kind is DiffKind.ADDED:
            for fname, value in e.added_fields.items():
                out.append(f"    {fname}: {_join_value(value)}")
            if e.children_summary:
                out.append(f"    (+ {e.children_summary} nested item(s))")
            for r in e.raw_added:
                out.append(f"    {r}")
        else:  # REMOVED
            for fname, value in e.removed_fields.items():
                out.append(f"    {fname}: {_join_value(value)}")
            if e.children_summary:
                out.append(f"    (- {e.children_summary} nested item(s))")
            for r in e.raw_removed:
                out.append(f"    {r}")
        out.append("")
    if not out:
        return "(configurations are identical)\n"
    return "\n".join(out)


# ----------------------------------------------------------------------- json


def format_json(entries: Iterable[DiffEntry], *, indent: int = 2) -> str:
    """Render the diff as JSON."""
    payload = []
    for e in entries:
        item = {
            "kind": e.kind.value,
            "path": list(e.path),
            "node_kind": e.node_kind,
        }
        if e.kind is DiffKind.MODIFIED:
            item["field_changes"] = [
                {
                    "field": f,
                    "before": list(b) if b is not None else None,
                    "after": list(a) if a is not None else None,
                }
                for f, b, a in e.field_changes
            ]
            if e.raw_added:
                item["raw_added"] = e.raw_added
            if e.raw_removed:
                item["raw_removed"] = e.raw_removed
        elif e.kind is DiffKind.ADDED:
            item["fields"] = {k: list(v) for k, v in e.added_fields.items()}
            if e.children_summary:
                item["nested_descendants"] = e.children_summary
            if e.raw_added:
                item["raw"] = e.raw_added
        else:
            item["fields"] = {k: list(v) for k, v in e.removed_fields.items()}
            if e.children_summary:
                item["nested_descendants"] = e.children_summary
            if e.raw_removed:
                item["raw"] = e.raw_removed
        payload.append(item)
    return json.dumps(payload, indent=indent)


# ----------------------------------------------------------------------- html


_HTML_HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>fgt-config-diff</title>
<style>
  :root {
    --bg: #0f1115; --fg: #e6e6e6; --muted: #9aa0a6;
    --add: #1f7a3a; --add-bg: #14331e;
    --rem: #a8323d; --rem-bg: #3a161b;
    --mod: #b58900; --mod-bg: #3a2e10;
    --card: #161a21; --border: #262b33;
  }
  @media (prefers-color-scheme: light) {
    :root {
      --bg: #fafbfc; --fg: #1f2328; --muted: #6e7781;
      --add: #1a7f37; --add-bg: #dafbe1;
      --rem: #cf222e; --rem-bg: #ffebe9;
      --mod: #9a6700; --mod-bg: #fff8c5;
      --card: #ffffff; --border: #d0d7de;
    }
  }
  body { background: var(--bg); color: var(--fg); font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; padding: 24px; }
  h1 { margin: 0 0 4px; font-size: 18px; }
  .meta { color: var(--muted); margin-bottom: 16px; font-size: 12px; }
  .summary { display: flex; gap: 12px; margin-bottom: 16px; }
  .pill { padding: 2px 10px; border-radius: 999px; font-size: 12px; border: 1px solid var(--border); }
  .pill.add { color: var(--add); border-color: var(--add); }
  .pill.rem { color: var(--rem); border-color: var(--rem); }
  .pill.mod { color: var(--mod); border-color: var(--mod); }
  .entry { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; margin-bottom: 8px; }
  .entry h3 { margin: 0 0 6px; font-size: 14px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .entry.add h3 { color: var(--add); }
  .entry.rem h3 { color: var(--rem); }
  .entry.mod h3 { color: var(--mod); }
  .field { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; padding: 1px 6px; border-radius: 4px; display: block; white-space: pre-wrap; word-break: break-word; }
  .field.add { background: var(--add-bg); }
  .field.rem { background: var(--rem-bg); }
  .field.mod { background: var(--mod-bg); }
  .empty { color: var(--muted); }
  .nested { color: var(--muted); font-style: italic; font-size: 12px; }
</style>
</head>
<body>
"""

_HTML_TAIL = "</body></html>\n"


def _classify(kind: DiffKind) -> str:
    return {DiffKind.ADDED: "add", DiffKind.REMOVED: "rem", DiffKind.MODIFIED: "mod"}[kind]


def format_html(
    entries: Iterable[DiffEntry],
    *,
    title: str = "FortiGate config diff",
    standalone: bool = True,
) -> str:
    """Render the diff as HTML.

    With ``standalone=True`` (the default) returns a complete document
    suitable for ``-o diff.html``. With ``standalone=False`` returns just the
    body fragment, used by the web UI to inject into its template.
    """
    entries = list(entries)
    counts = {DiffKind.ADDED: 0, DiffKind.REMOVED: 0, DiffKind.MODIFIED: 0}
    for e in entries:
        counts[e.kind] += 1

    parts: List[str] = []
    if standalone:
        parts.append(_HTML_HEAD)
        parts.append(f"<h1>{escape(title)}</h1>")
        parts.append('<div class="meta">Generated by fgt-config-diff</div>')

    parts.append('<div class="summary">')
    parts.append(
        f'<span class="pill add">+ {counts[DiffKind.ADDED]} added</span>'
    )
    parts.append(
        f'<span class="pill rem">- {counts[DiffKind.REMOVED]} removed</span>'
    )
    parts.append(
        f'<span class="pill mod">~ {counts[DiffKind.MODIFIED]} modified</span>'
    )
    parts.append("</div>")

    if not entries:
        parts.append('<p class="empty">Configurations are identical.</p>')

    for e in entries:
        cls = _classify(e.kind)
        glyph = {DiffKind.ADDED: "+", DiffKind.REMOVED: "-", DiffKind.MODIFIED: "~"}[
            e.kind
        ]
        parts.append(f'<div class="entry {cls}">')
        parts.append(
            f"<h3>{glyph} {escape(e.node_kind)} {escape(_path_label(e))}</h3>"
        )
        if e.kind is DiffKind.MODIFIED:
            for fname, before, after in e.field_changes:
                if before is None:
                    parts.append(
                        f'<span class="field add">+ {escape(fname)}: {escape(_join_value(after or ()))}</span>'
                    )
                elif after is None:
                    parts.append(
                        f'<span class="field rem">- {escape(fname)}: {escape(_join_value(before))}</span>'
                    )
                else:
                    parts.append(
                        f'<span class="field mod">~ {escape(fname)}: '
                        f'{escape(_join_value(before))} → {escape(_join_value(after))}</span>'
                    )
            for r in e.raw_removed:
                parts.append(f'<span class="field rem">- {escape(r)}</span>')
            for r in e.raw_added:
                parts.append(f'<span class="field add">+ {escape(r)}</span>')
        elif e.kind is DiffKind.ADDED:
            for fname, value in e.added_fields.items():
                parts.append(
                    f'<span class="field add">{escape(fname)}: {escape(_join_value(value))}</span>'
                )
            if e.children_summary:
                parts.append(
                    f'<div class="nested">+ {e.children_summary} nested item(s)</div>'
                )
        else:
            for fname, value in e.removed_fields.items():
                parts.append(
                    f'<span class="field rem">{escape(fname)}: {escape(_join_value(value))}</span>'
                )
            if e.children_summary:
                parts.append(
                    f'<div class="nested">- {e.children_summary} nested item(s)</div>'
                )
        parts.append("</div>")

    if standalone:
        parts.append(_HTML_TAIL)
    return "\n".join(parts)
