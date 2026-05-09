"""Parser for FortiGate (FortiOS) configuration files.

FortiGate configs use a hierarchical block syntax::

    config <section> [<sub> ...]
        set <field> <value> [<value> ...]
        unset <field>
        config <subsection>
            ...
        end
        edit <key>
            set <field> <value>
            ...
        next
    end

This module turns that text into a tree of :class:`ConfigNode` objects that
preserve enough structure for a meaningful diff: section paths, record keys
inside ``edit`` blocks, and per-field values (with their tokenisation).

The parser is intentionally permissive: real-world FortiGate dumps include
comments, blank lines, sub-sections inside edits, and very long quoted
values. Unknown directives are passed through as raw lines so that nothing is
silently dropped from a diff.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator, List, Optional, Tuple, Union


class ParseError(Exception):
    """Raised when the input is not a valid FortiGate configuration."""

    def __init__(self, message: str, line_number: int, line: str = "") -> None:
        self.line_number = line_number
        self.line = line
        super().__init__(f"line {line_number}: {message}")


@dataclass
class ConfigNode:
    """A node in the parsed configuration tree.

    Three node kinds:

    * ``section`` — a ``config X`` block (top level or nested).
    * ``edit``    — a record inside a ``config`` table, keyed by a name/id.
    * ``root``    — the synthetic root that holds top-level sections.

    Fields:
        kind: one of ``"root"``, ``"section"``, ``"edit"``.
        name: section path components (for sections) or the edit key (for edits).
        settings: ordered mapping of field name -> tuple of token values.
        unsets: ordered list of fields explicitly unset.
        children: nested nodes (sub-sections inside sections, sub-sections
            and edits inside edits).
        raw: any unrecognised lines, kept verbatim and reported in the diff.
    """

    kind: str
    name: str = ""
    settings: "dict[str, tuple[str, ...]]" = field(default_factory=dict)
    unsets: List[str] = field(default_factory=list)
    children: List["ConfigNode"] = field(default_factory=list)
    raw: List[str] = field(default_factory=list)

    # ------------------------------------------------------------------ helpers

    def child(self, kind: str, name: str) -> Optional["ConfigNode"]:
        for c in self.children:
            if c.kind == kind and c.name == name:
                return c
        return None

    def add_child(self, node: "ConfigNode") -> None:
        self.children.append(node)


# ---------------------------------------------------------------------- tokens


def _tokenize(line: str) -> List[str]:
    """Split a FortiGate directive into tokens, respecting double quotes.

    Quoted values keep their inner whitespace as a single token, with the
    surrounding quotes preserved. Backslash-escaped quotes inside a quoted
    string are preserved as ``\\"`` in the token (FortiGate's own format).
    """

    tokens: List[str] = []
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c.isspace():
            i += 1
            continue
        if c == '"':
            start = i
            i += 1
            while i < n:
                if line[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if line[i] == '"':
                    i += 1
                    break
                i += 1
            tokens.append(line[start:i])
            continue
        start = i
        while i < n and not line[i].isspace():
            i += 1
        tokens.append(line[start:i])
    return tokens


def _strip_comment(line: str) -> str:
    """Strip a trailing ``#`` comment, but never inside a quoted value."""
    in_quote = False
    out = []
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c == '"' and (i == 0 or line[i - 1] != "\\"):
            in_quote = not in_quote
        if c == "#" and not in_quote:
            break
        out.append(c)
        i += 1
    return "".join(out).rstrip()


# ---------------------------------------------------------------------- parser


def parse(text: str) -> ConfigNode:
    """Parse FortiGate config text into a tree."""
    root = ConfigNode(kind="root")
    stack: List[ConfigNode] = [root]
    lines = text.splitlines()

    for lineno, raw in enumerate(lines, start=1):
        stripped = _strip_comment(raw).strip()
        if not stripped:
            continue
        tokens = _tokenize(stripped)
        if not tokens:
            continue

        head = tokens[0]
        current = stack[-1]

        if head == "config":
            if len(tokens) < 2:
                raise ParseError("'config' requires a section name", lineno, raw)
            # Section name keeps its sub-tokens joined; this matches how
            # 'config firewall policy' / 'config system global' read naturally.
            name = " ".join(tokens[1:])
            node = ConfigNode(kind="section", name=name)
            current.add_child(node)
            stack.append(node)
            continue

        if head == "edit":
            if current.kind != "section":
                raise ParseError(
                    "'edit' is only valid inside a 'config' section", lineno, raw
                )
            if len(tokens) < 2:
                raise ParseError("'edit' requires a key", lineno, raw)
            key = " ".join(tokens[1:])
            node = ConfigNode(kind="edit", name=key)
            current.add_child(node)
            stack.append(node)
            continue

        if head == "next":
            if current.kind != "edit":
                raise ParseError("'next' without matching 'edit'", lineno, raw)
            stack.pop()
            continue

        if head == "end":
            if current.kind != "section":
                raise ParseError("'end' without matching 'config'", lineno, raw)
            stack.pop()
            continue

        if head == "set":
            if len(tokens) < 3:
                raise ParseError(
                    "'set' requires a field name and at least one value",
                    lineno,
                    raw,
                )
            current.settings[tokens[1]] = tuple(tokens[2:])
            continue

        if head == "unset":
            if len(tokens) < 2:
                raise ParseError("'unset' requires a field name", lineno, raw)
            current.unsets.append(tokens[1])
            # Make sure a previous 'set' for the same field is removed so the
            # final state of the node reflects the unset.
            current.settings.pop(tokens[1], None)
            continue

        # Unknown directive — keep the original line so it shows up in diffs
        # rather than being silently dropped.
        current.raw.append(stripped)

    if len(stack) != 1:
        unclosed = stack[-1]
        raise ParseError(
            f"unclosed {unclosed.kind} '{unclosed.name}' at end of input",
            len(lines),
        )
    return root


def parse_file(path: Union[str, Path]) -> ConfigNode:
    """Parse a FortiGate config file from disk."""
    p = Path(path)
    return parse(p.read_text(encoding="utf-8", errors="replace"))


# ------------------------------------------------------------ tree iteration


def iter_paths(
    node: ConfigNode, prefix: Tuple[str, ...] = ()
) -> Iterator[Tuple[Tuple[str, ...], ConfigNode]]:
    """Yield ``(path, node)`` for every section/edit in the tree.

    Useful for tests and for the differ to align nodes by path.
    """
    if node.kind == "root":
        for c in node.children:
            yield from iter_paths(c, prefix)
        return
    label = f"{node.kind}:{node.name}"
    path = prefix + (label,)
    yield path, node
    for c in node.children:
        yield from iter_paths(c, path)


def iter_top_sections(node: ConfigNode) -> Iterable[ConfigNode]:
    """Yield top-level ``config`` sections under the synthetic root."""
    for c in node.children:
        if c.kind == "section":
            yield c
