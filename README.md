# fgt-config-diff

A diff tool for **FortiGate** firewall configuration files (`config ... end` / `edit ... next` syntax).
Comes with a command-line interface and a small Flask web UI for side-by-side comparison.

## Why

FortiGate configs are hierarchical and noisy. A plain `diff` tells you a line changed, not *which object on which policy in which VDOM*. `fgt-config-diff` parses both files into a tree, walks the tree, and reports what was **added**, **removed**, or **modified** in terms FortiGate admins recognise.

## Features

- Parses the standard FortiGate `config / edit / set / unset / next / end` syntax, including nested sections.
- Tree-aware diff: changes are reported by their full path (e.g. `firewall policy > 17 > srcaddr`).
- Output formats: human-readable text, structured JSON, or self-contained HTML.
- CLI for scripts and pipelines.
- Local web UI for ad-hoc comparison — paste two configs in the browser, get a colourised diff.
- Zero runtime dependencies for the CLI core (Flask only required for the web UI).

## Install

```bash
git clone https://github.com/MichealGarner/fgt-config-diff.git
cd fgt-config-diff
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .[web]
```

## CLI usage

```bash
fgt-config-diff before.conf after.conf                # text diff
fgt-config-diff before.conf after.conf -f json         # JSON
fgt-config-diff before.conf after.conf -f html -o diff.html
fgt-config-diff before.conf after.conf --only firewall # filter by top-level section
```

Exit code is `0` when configs are identical, `1` when they differ, `2` on parse errors — handy for CI checks.

## Web UI

```bash
fgt-config-diff-web                  # http://127.0.0.1:5000
```

Paste the *before* config on the left, the *after* config on the right, click **Diff**.

## Example

```text
~ system global
    ~ hostname: "FGT-A" -> "FGT-B"
    + admin-https-redirect: enable

+ firewall address > Internal-DMZ
    subnet: 10.0.20.0 255.255.255.0

- firewall policy > 17
    name: "Allow-DNS-Out"
    srcintf: "internal"
```

`+` added, `-` removed, `~` modified.

## Development

```bash
pip install -e .[dev]
pytest
```

## License

MIT — see [LICENSE](LICENSE).
