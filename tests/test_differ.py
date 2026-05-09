"""Tests for fgt_config_diff.differ and the formatters."""

import json

from fgt_config_diff.differ import DiffKind, diff
from fgt_config_diff.formatter import format_html, format_json, format_text
from fgt_config_diff.parser import parse


BEFORE = """
config system global
    set hostname "FGT-A"
    set timezone 04
end
config firewall address
    edit "Internal-LAN"
        set subnet 10.0.0.0 255.255.0.0
    next
    edit "Branch-A"
        set subnet 10.10.0.0 255.255.0.0
    next
end
config firewall policy
    edit 1
        set name "Allow-LAN-Out"
        set service "ALL"
    next
    edit 17
        set name "Allow-DNS-Out"
    next
end
"""

AFTER = """
config system global
    set hostname "FGT-B"
    set timezone 04
    set strong-crypto enable
end
config firewall address
    edit "Internal-LAN"
        set subnet 10.0.0.0 255.255.0.0
    next
    edit "Branch-A"
        set subnet 10.10.0.0 255.255.0.0
    next
    edit "Internal-DMZ"
        set subnet 10.0.20.0 255.255.255.0
    next
end
config firewall policy
    edit 1
        set name "Allow-LAN-Out"
        set service "ALL"
        set utm-status enable
    next
end
"""


def test_identical_configs_produce_no_entries():
    tree = parse(BEFORE)
    assert diff(tree, tree) == []


def test_modified_field_in_section():
    entries = diff(parse(BEFORE), parse(AFTER))
    sys_global = next(
        e for e in entries if e.path == ("system global",) and e.node_kind == "section"
    )
    assert sys_global.kind is DiffKind.MODIFIED
    field_map = {f: (b, a) for f, b, a in sys_global.field_changes}
    assert field_map["hostname"] == (('"FGT-A"',), ('"FGT-B"',))
    # The 'strong-crypto' field was added.
    assert field_map["strong-crypto"] == (None, ("enable",))


def test_added_edit_entry():
    entries = diff(parse(BEFORE), parse(AFTER))
    added = [e for e in entries if e.kind is DiffKind.ADDED]
    paths = {e.path for e in added}
    assert ("firewall address", '"Internal-DMZ"') in paths


def test_removed_edit_entry():
    entries = diff(parse(BEFORE), parse(AFTER))
    removed = [e for e in entries if e.kind is DiffKind.REMOVED]
    paths = {e.path for e in removed}
    assert ("firewall policy", "17") in paths


def test_only_filter_limits_top_section():
    entries = diff(parse(BEFORE), parse(AFTER), only="firewall")
    # No system-global modification should appear.
    for e in entries:
        assert not (e.path and e.path[0].startswith("system"))


def test_format_text_includes_glyphs():
    entries = diff(parse(BEFORE), parse(AFTER))
    out = format_text(entries)
    assert "~ section system global" in out
    assert "+ edit firewall address > \"Internal-DMZ\"" in out
    assert "- edit firewall policy > 17" in out


def test_format_json_is_valid():
    entries = diff(parse(BEFORE), parse(AFTER))
    payload = json.loads(format_json(entries))
    assert isinstance(payload, list) and payload
    kinds = {item["kind"] for item in payload}
    assert kinds == {"added", "removed", "modified"}


def test_format_html_standalone_has_doctype():
    entries = diff(parse(BEFORE), parse(AFTER))
    out = format_html(entries, standalone=True)
    assert out.startswith("<!doctype html>")
    assert "fgt-config-diff" in out


def test_format_html_fragment_has_no_doctype():
    entries = diff(parse(BEFORE), parse(AFTER))
    out = format_html(entries, standalone=False)
    assert "<!doctype html>" not in out
    assert 'class="entry' in out


def test_identical_text_message():
    tree = parse(BEFORE)
    assert "identical" in format_text(diff(tree, tree))
