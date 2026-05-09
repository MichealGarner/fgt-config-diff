"""Tests for fgt_config_diff.parser."""

import pytest

from fgt_config_diff.parser import ParseError, _tokenize, parse


def test_tokenize_quoted_value_keeps_spaces():
    assert _tokenize('set name "Allow LAN Out"') == ["set", "name", '"Allow LAN Out"']


def test_tokenize_multiple_unquoted_values():
    assert _tokenize("set subnet 10.0.0.0 255.255.0.0") == [
        "set",
        "subnet",
        "10.0.0.0",
        "255.255.0.0",
    ]


def test_parse_simple_section():
    text = """
config system global
    set hostname "FGT-A"
    set timezone 04
end
"""
    tree = parse(text)
    assert len(tree.children) == 1
    section = tree.children[0]
    assert section.kind == "section"
    assert section.name == "system global"
    assert section.settings == {
        "hostname": ('"FGT-A"',),
        "timezone": ("04",),
    }


def test_parse_edit_block():
    text = """
config firewall address
    edit "Internal-LAN"
        set subnet 10.0.0.0 255.255.0.0
    next
    edit "Branch-A"
        set subnet 10.10.0.0 255.255.0.0
    next
end
"""
    tree = parse(text)
    section = tree.children[0]
    assert section.name == "firewall address"
    assert len(section.children) == 2
    a, b = section.children
    assert a.kind == "edit"
    assert a.name == '"Internal-LAN"'
    assert a.settings["subnet"] == ("10.0.0.0", "255.255.0.0")
    assert b.name == '"Branch-A"'


def test_unset_removes_prior_set():
    text = """
config system global
    set hostname "FGT-A"
    unset hostname
end
"""
    tree = parse(text)
    section = tree.children[0]
    assert "hostname" not in section.settings
    assert section.unsets == ["hostname"]


def test_comment_stripping_outside_quotes():
    text = """
config system global
    set hostname "FGT-A" # inline comment
end
"""
    tree = parse(text)
    section = tree.children[0]
    assert section.settings == {"hostname": ('"FGT-A"',)}


def test_unclosed_section_raises():
    text = "config system global\n    set hostname \"FGT-A\"\n"
    with pytest.raises(ParseError):
        parse(text)


def test_edit_outside_section_raises():
    text = "edit foo\nnext\n"
    with pytest.raises(ParseError):
        parse(text)


def test_nested_section_inside_edit():
    text = """
config firewall vip
    edit "web"
        set extip 1.2.3.4
        config mappedip
            edit 1
                set range 10.0.0.10
            next
        end
    next
end
"""
    tree = parse(text)
    vip = tree.children[0]
    web = vip.children[0]
    assert web.kind == "edit"
    nested = web.children[0]
    assert nested.kind == "section"
    assert nested.name == "mappedip"
    assert nested.children[0].name == "1"
