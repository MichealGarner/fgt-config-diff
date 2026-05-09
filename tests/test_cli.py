"""Smoke tests for the CLI entry point."""

import json
from pathlib import Path

import pytest

from fgt_config_diff.cli import main


EX = Path(__file__).resolve().parent.parent / "examples"


def test_cli_text(capsys):
    rc = main([str(EX / "before.conf"), str(EX / "after.conf"), "--no-color"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "system global" in out
    assert "Internal-DMZ" in out


def test_cli_identical(capsys):
    rc = main([str(EX / "before.conf"), str(EX / "before.conf"), "--no-color"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "identical" in out


def test_cli_json(capsys):
    rc = main([str(EX / "before.conf"), str(EX / "after.conf"), "-f", "json"])
    out = capsys.readouterr().out
    assert rc == 1
    payload = json.loads(out)
    assert isinstance(payload, list) and payload


def test_cli_html_to_file(tmp_path, capsys):
    out_file = tmp_path / "diff.html"
    rc = main(
        [
            str(EX / "before.conf"),
            str(EX / "after.conf"),
            "-f",
            "html",
            "-o",
            str(out_file),
        ]
    )
    assert rc == 1
    content = out_file.read_text()
    assert content.startswith("<!doctype html>")
    assert "Internal-DMZ" in content


def test_cli_missing_file(capsys):
    rc = main([str(EX / "nope.conf"), str(EX / "after.conf")])
    assert rc == 2


def test_cli_only_filter(capsys):
    rc = main(
        [
            str(EX / "before.conf"),
            str(EX / "after.conf"),
            "--only",
            "firewall",
            "--no-color",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 1
    assert "system global" not in out
    assert "firewall" in out
