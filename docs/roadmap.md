# Roadmap

## v0.1.0 — Shippable core

- [x] Real localization corpus extraction
- [x] Ordered OpenType cmap routing
- [x] Blank mapped-outline detection
- [x] Terminal, JSON, HTML, and SARIF
- [x] Missing/blank/fallback policy
- [x] TTF/WOFF/WOFF2 routed subsets
- [x] Composite GitHub Action
- [x] Generated clean and known-bad fixtures

## v0.2 — Engine-aware evidence

- HarfBuzz shaping audit for clusters and variation sequences
- Unity TextMeshPro character-table adapter
- Godot font fallback resource adapter
- CSS `font-family` parser and per-selector route profiles
- Per-locale fallback budgets

Suggested `good first issue`:

- Add Fluent `.ftl` value extraction.
- Add Android `strings.xml` extraction with source locations.
- Add iOS `.xcstrings` extraction.
- Add `--only-script` report filtering.

## v0.3 — Review at scale

- Baseline/diff mode for pull requests
- SARIF fingerprints stable across line moves
- Report artifact comparison
- Configurable sample-position limit
- Monorepo aggregation without exposing full copy

## v0.4 — Font production feedback

- GSUB/GPOS feature summaries for routed scripts
- Color font table-aware blank checks
- Variable-font instance audit
- License-policy hooks with user-maintained allowlists

Roadmap items are proposals, not release promises. Each must preserve deterministic non-networked scans and the report privacy boundary.
