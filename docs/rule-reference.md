# Rule reference

## GR001 — Missing glyph

No configured font face maps a source character in its best Unicode `cmap`.

Default severity: error.

Repair:

1. Confirm the character is intended product copy and not a parsing mistake.
2. Add the glyph to the correct licensed font or add a suitable fallback face in the application's real order.
3. If the scalar is a deliberate control/private protocol token, add a narrow documented ignore entry.
4. Rerun the exact scan and inspect every source position.

## GR002 — Blank mapped glyph

The selected face maps a visible scalar to a glyph, but drawing that glyph produces no vector bounds.

Default severity: error.

Common causes:

- an accidentally empty glyph slot;
- a placeholder mapping created during font production;
- a color bitmap/SVG glyph not represented by normal vector bounds;
- a deliberate spacing behavior on a scalar GlyphRoute considers visible.

Repair:

1. Open the face and glyph name shown in the JSON report in a font editor.
2. Check whether the font uses a non-vector color table.
3. Replace/fix the font or add an earlier correct fallback.
4. For a valid engine-specific edge case, document it and use a narrowly scoped ignore until a dedicated adapter exists.

## GR003 — Fallback budget exceeded

The percentage of non-ignored character **occurrences** handled by fonts after index `0` exceeds `max_fallback_percent`.

Default severity: warning in SARIF, but it fails the CLI policy when configured.

Occurrence weighting catches a fallback used constantly by one language even if it covers few unique codepoints.

Repair:

1. Inspect the font route table and script distribution.
2. Verify the configured order matches the application.
3. Decide whether the primary font is intentionally Latin-only. If so, set a realistic documented budget.
4. If not, use a primary face with the intended coverage or split budgets by future per-locale scans.

## CLI policy

```toml
[policy]
fail_on = "missing-or-blank" # missing | missing-or-blank | never
max_fallback_percent = 35
```

`fail_on = "never"` is useful for building a demonstration report. It does not hide findings; it only changes the exit policy. Production CI should normally use `missing-or-blank`.
