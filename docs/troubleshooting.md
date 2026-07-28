# Troubleshooting and repair flow

Always rerun the failed command first. Run `python scripts/check.py` only after the focused command passes.

| Failure | Focused command | Repair |
| --- | --- | --- |
| Formatting | `ruff format .` | Review the diff, then rerun `ruff format --check .` |
| Lint | `ruff check . --fix` | Review safe fixes; resolve remaining diagnostics manually |
| Types | `mypy src/glyphroute` | Fix the typed boundary; do not add broad `Any` or global ignores |
| Unit/coverage | `coverage run -m unittest discover -s tests -v && coverage report` | Reproduce the named test, repair behavior, add regression coverage |
| Clean sample fails | `glyphroute scan --config examples/glyphroute.toml` | Regenerate fixtures, then inspect font order and extracted scalars |
| Risk sample unexpectedly passes | `glyphroute scan --config examples/glyphroute-risk.toml` | Restore both intentional defects; expected exit code is exactly `1` |
| Build | `python -m build` | Check `pyproject.toml`, package data, and clean-environment dependencies |
| Metadata | `twine check dist/*` | Repair README rendering or package metadata |
| WOFF2 subset | `python -m pip install -e ".[woff]"` | Install Brotli support, then rerun the subset command |

## “No sources configured”

Supply both the source corpus and ordered fonts through a config:

```bash
glyphroute init
```

Or use repeatable CLI flags:

```bash
glyphroute scan \
  --source "locales/**/*.json" \
  --font "Primary=fonts/Primary.ttf" \
  --font "CJK=fonts/NotoSansCJK.otf"
```

## “Source patterns matched no supported text files”

1. Run from the directory you expect.
2. Remember that paths in a TOML config are relative to that config file.
3. Check the [supported extension list](input-formats.md).
4. Quote `**` globs so your shell does not expand them differently.

## “Font has no Unicode cmap”

The file may be:

- corrupt or mislabeled;
- a legacy symbol font without a Unicode mapping;
- the wrong face in a TTC/OTC collection.

Inspect a collection face explicitly:

```bash
glyphroute inspect fonts/Collection.ttc#1
```

Then set `face = 1` in the relevant `[[fonts]]` table.

## A real character is reported missing

Do not immediately add it to `ignore`.

1. Open the source and confirm the shown relative path, line, column, and JSON-like location.
2. Use `glyphroute inspect` on each font and check that the expected face was selected.
3. Add or repair a licensed font in the application's real order.
4. Rerun the scan and inspect the fallback percentage; adding a catch-all font can mask design inconsistency.

## HTML opens but looks empty

The report is a self-contained UTF-8 file. Check that:

- the file was not truncated by an artifact system;
- browser extensions did not block inline script;
- the embedded table is present even when JavaScript is disabled.

The JSON report is the source of truth for automation.

## CI works locally but fails in GitHub Actions

Compare:

- exact font files and Git LFS availability;
- filename case (Linux runners are case-sensitive);
- Python version;
- whether generated/local-only localization files are committed;
- config paths relative to the checked-out repository.

Download the HTML and JSON workflow artifacts before changing policy.

## Release workflow fails

1. Confirm the tag points to the intended tested commit.
2. Run `python scripts/check.py` locally.
3. Delete only a draft/failed Release if necessary; do not move a published semantic-version tag silently.
4. Recreate a corrected tag only before public consumption, or publish a patch version.
