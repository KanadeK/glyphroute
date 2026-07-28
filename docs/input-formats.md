# Input formats

GlyphRoute extracts user-facing strings where a safe, deterministic strategy exists.

| Extension | v0.1.0 extraction |
| --- | --- |
| `.json`, `.arb` | Recursive string values; keys only with `include_keys = true` |
| `.toml` | Recursive string values; keys optional |
| `.csv`, `.tsv` | Every non-empty cell |
| `.po`, `.pot` | `msgstr` values; `msgid` also when keys are included |
| `.properties` | Values after the key separator; comments skipped |
| `.strings` | Apple strings values; keys optional |
| `.yaml`, `.yml` | Conservative single-line scalar/list extraction |
| `.md`, `.markdown` | Prose after removing fenced/inline code, URLs, HTML tags, and basic markup |
| `.txt` | Entire UTF-8 text |

Unsupported extensions are ignored during directory/glob expansion. Explicitly matched invalid UTF-8 or malformed structured files fail with exit code `2`; GlyphRoute does not guess an encoding or silently scan replacement characters.

## Paths

`sources` accepts:

- an individual file;
- a directory, recursively;
- `*`, `?`, character classes, and `**` recursive globs;
- an absolute path outside the config directory.

Default exclusions cover `.git`, virtual environments, `node_modules`, build output, and Python caches. Add project-specific exclusions:

```toml
[scan]
sources = ["locales", "content/**/*.md"]
exclude = ["**/snapshots/**", "**/vendor-copy/**"]
```

## Normalization

Choose `NFC`, `NFD`, `NFKC`, `NFKD`, or `none`.

`NFC` is the default because many products intend precomposed user-facing text. If your rendering engine deliberately uses decomposed sequences, choose `NFD` and ensure combining marks exist in the chain.

Normalization changes the scalar sequence being checked, not the source file. GlyphRoute never rewrites localization files.

## Ignoring codepoints

Joiners, variation selectors, bidi controls, and common line controls are ignored by default because they do not normally require independent glyph outlines. Add narrowly justified exceptions:

```toml
[scan]
ignore = ["U+00AD", "U+E000-U+E00F"]
```

Do not ignore a character merely to make CI green. Document private-use mappings alongside the font source and add a regression fixture.

## File size

The default per-file limit is 5 MiB. Oversized matched files are skipped with a warning; if every match is skipped the command fails. Raise it explicitly only when the input is genuinely a localization corpus:

```toml
[scan]
max_file_size = 10485760
```
