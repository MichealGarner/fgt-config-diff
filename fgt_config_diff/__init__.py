"""fgt-config-diff — parse and diff FortiGate firewall configurations."""

from .parser import parse, parse_file, ConfigNode, ParseError
from .differ import diff, DiffEntry, DiffKind
from .formatter import format_text, format_json, format_html

__all__ = [
    "parse",
    "parse_file",
    "ConfigNode",
    "ParseError",
    "diff",
    "DiffEntry",
    "DiffKind",
    "format_text",
    "format_json",
    "format_html",
]

__version__ = "0.1.0"
