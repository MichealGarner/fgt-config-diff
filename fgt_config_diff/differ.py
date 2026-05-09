"""Diff two parsed FortiGate configurations.

The differ walks two :class:`~fgt_config_diff.parser.ConfigNode` trees in
parallel, aligning nodes by ``(kind, name)``. For every aligned node it
compares ``settings``, ``unsets``, and ``raw`` entries; for unaligned nodes
it emits a single ``added`` or ``removed`` entry that captures the whole
subtree at a glance.

Output is a flat list of :class:`DiffEntry` records, ordered roughly the way
they appear in the source so that text output is easy to scan.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, List, Optional, Tuple

from .parser import ConfigNode


class DiffKind(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"


@dataclass
class DiffEntry:
    """A single difference between two configurations.

    Fields:
        kind: one of ``DiffKind``.
        path: the path to the node, e.g. ``("firewall policy", "17")``.
        node_kind: ``"section"`` or ``"edit"``.
        field_changes: for *modified* entries, a list of ``(field, before, after)``
            triples. ``before`` or ``after`` is ``None`` when the field was
            added or removed at this level.
        added_fields: for *added* whole-subtree entries, the settings that
            describe the new node (helps inline rendering).
        removed_fields: same idea for *removed* whole-subtree entries.
        children_summary: number of nested children under an added/removed
            subtree, for compact text output.
        raw_added / raw_removed: passthrough lines for unrecognised directives.
    """

    kind: DiffKind
    path: Tuple[str, ...]
    node_kind: str
    field_changes: List[Tuple[str, Optional[Tuple[str, ...]], Optional[Tuple[str, ...]]]] = field(
        default_factory=list
    )
    added_fields: "dict[str, tuple[str, ...]]" = field(default_factory=dict)
    removed_fields: "dict[str, tuple[str, ...]]" = field(default_factory=dict)
    children_summary: int = 0
    raw_added: List[str] = field(default_factory=list)
    raw_removed: List[str] = field(default_factory=list)


def _count_descendants(node: ConfigNode) -> int:
    n = len(node.children)
    for c in node.children:
        n += _count_descendants(c)
    return n


def _flatten_subtree_fields(node: ConfigNode) -> "dict[str, tuple[str, ...]]":
    # Only the top node's own settings — nested children are summarised by count.
    return dict(node.settings)


def _diff_pair(
    a: ConfigNode,
    b: ConfigNode,
    path: Tuple[str, ...],
    out: List[DiffEntry],
    only: Optional[str] = None,
) -> None:
    """Diff two aligned nodes (same kind, same name) and recurse into children."""

    # Field-level diff at this node.
    field_changes: List[
        Tuple[str, Optional[Tuple[str, ...]], Optional[Tuple[str, ...]]]
    ] = []

    a_keys = list(a.settings.keys())
    b_keys = list(b.settings.keys())
    seen: set[str] = set()
    # Walk in the order they appeared in 'a' first, then any new ones from 'b'.
    for k in a_keys:
        seen.add(k)
        av = a.settings.get(k)
        bv = b.settings.get(k)
        if bv is None:
            field_changes.append((k, av, None))
        elif av != bv:
            field_changes.append((k, av, bv))
    for k in b_keys:
        if k in seen:
            continue
        field_changes.append((k, None, b.settings.get(k)))

    raw_added = [r for r in b.raw if r not in a.raw]
    raw_removed = [r for r in a.raw if r not in b.raw]

    if field_changes or raw_added or raw_removed:
        out.append(
            DiffEntry(
                kind=DiffKind.MODIFIED,
                path=path,
                node_kind=a.kind if a.kind != "root" else "section",
                field_changes=field_changes,
                raw_added=raw_added,
                raw_removed=raw_removed,
            )
        )

    # Align children by (kind, name), preserving 'a' order then appending
    # children that exist only in 'b'.
    a_index = {(c.kind, c.name): c for c in a.children}
    b_index = {(c.kind, c.name): c for c in b.children}

    for c in a.children:
        key = (c.kind, c.name)
        child_path = path + (c.name,) if a.kind != "root" else (c.name,)
        if key not in b_index:
            if only and not _matches_filter(child_path, only):
                continue
            out.append(
                DiffEntry(
                    kind=DiffKind.REMOVED,
                    path=child_path,
                    node_kind=c.kind,
                    removed_fields=_flatten_subtree_fields(c),
                    children_summary=_count_descendants(c),
                    raw_removed=list(c.raw),
                )
            )
        else:
            if only and not _matches_filter(child_path, only):
                continue
            _diff_pair(c, b_index[key], child_path, out, only=only)

    for c in b.children:
        key = (c.kind, c.name)
        if key in a_index:
            continue
        child_path = path + (c.name,) if b.kind != "root" else (c.name,)
        if only and not _matches_filter(child_path, only):
            continue
        out.append(
            DiffEntry(
                kind=DiffKind.ADDED,
                path=child_path,
                node_kind=c.kind,
                added_fields=_flatten_subtree_fields(c),
                children_summary=_count_descendants(c),
                raw_added=list(c.raw),
            )
        )


def _matches_filter(path: Tuple[str, ...], only: str) -> bool:
    if not path:
        return True
    return path[0].startswith(only)


def diff(
    before: ConfigNode,
    after: ConfigNode,
    *,
    only: Optional[str] = None,
) -> List[DiffEntry]:
    """Return a list of differences between two parsed configs.

    Args:
        before: the parsed *before* tree (root node).
        after: the parsed *after* tree (root node).
        only: optional prefix filter on the top-level section name, e.g.
            ``"firewall"`` to limit output to ``config firewall ...`` blocks.
    """
    out: List[DiffEntry] = []
    _diff_pair(before, after, path=(), out=out, only=only)
    return out


def is_identical(entries: Iterable[DiffEntry]) -> bool:
    """Convenience: True if no diff entries were produced."""
    for _ in entries:
        return False
    return True
