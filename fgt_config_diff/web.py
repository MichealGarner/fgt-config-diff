"""Tiny Flask web UI for fgt-config-diff.

Run with ``fgt-config-diff-web`` (or ``python -m fgt_config_diff.web``)
and open http://127.0.0.1:5000/. Two textareas accept paste-in configs;
submitting renders the diff as an HTML fragment using the same formatter
as the CLI's ``--format html`` output.
"""

from __future__ import annotations

import argparse
from typing import Optional

try:
    from flask import Flask, render_template, request
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "Flask is not installed. Install the web extra with: "
        "pip install 'fgt-config-diff[web]'"
    ) from exc

from .differ import diff
from .formatter import format_html
from .parser import ParseError, parse


def create_app() -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")

    @app.route("/", methods=["GET", "POST"])
    def index():
        before_text = ""
        after_text = ""
        diff_html = ""
        error: Optional[str] = None
        only = ""

        if request.method == "POST":
            before_text = request.form.get("before", "")
            after_text = request.form.get("after", "")
            only = request.form.get("only", "").strip()
            try:
                before_tree = parse(before_text)
                after_tree = parse(after_text)
            except ParseError as exc:
                error = str(exc)
            else:
                entries = diff(before_tree, after_tree, only=only or None)
                diff_html = format_html(entries, standalone=False)

        return render_template(
            "index.html",
            before=before_text,
            after=after_text,
            only=only,
            diff_html=diff_html,
            error=error,
        )

    return app


def main() -> int:  # pragma: no cover
    p = argparse.ArgumentParser(prog="fgt-config-diff-web")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=5000)
    p.add_argument("--debug", action="store_true")
    args = p.parse_args()
    app = create_app()
    app.run(host=args.host, port=args.port, debug=args.debug)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
