# Contributing

GlyphRoute welcomes small, evidence-backed improvements.

## Before opening code

1. Search existing issues.
2. For a new format or engine adapter, describe the real workflow and provide a tiny generated or redistributable fixture.
3. Never upload proprietary copy, commercial fonts, or personal data.

## Development

```bash
git clone https://github.com/KanadeK/glyphroute.git
cd glyphroute
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev,woff]"
python scripts/check.py
```

Focused commands are documented in [docs/troubleshooting.md](docs/troubleshooting.md).

## Design invariants

- Scans remain deterministic and local by default.
- CLI behavior is usable without the HTML report.
- A report never contains full source messages, absolute project roots, or font bytes.
- The known-bad fixture must exit `1`; tests must not “fix” it into a pass.
- Font licensing is explicit. Fixtures must be generated here or have clear redistribution rights.
- New warnings need a stable rule ID, clear repair guidance, and regression tests.

## Pull requests

- Use a focused branch and Conventional Commit-style message.
- Add tests that fail before and pass after the change.
- Update user-facing docs and `CHANGELOG.md`.
- Run `python scripts/check.py`.
- Explain the user impact and exact validation in the PR body.

Maintainers may ask to split unrelated behavior. A passing check is necessary, not sufficient: parser safety, privacy, licensing, and stable CLI contracts are reviewed explicitly.
