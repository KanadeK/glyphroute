# Architecture

GlyphRoute is deliberately a small pipeline rather than a UI wrapped around a font parser.

```mermaid
flowchart TD
    A["Configured source files"] --> B["Format-aware extraction"]
    B --> C["Unicode normalization + occurrence index"]
    D["Ordered font faces"] --> E["OpenType cmap + outline inspection"]
    C --> F["Deterministic route engine"]
    E --> F
    F --> G["Policy gate"]
    F --> H["Terminal / JSON / HTML / SARIF"]
    F --> I["Routed font subsets + CSS"]
```

## Modules

| Module | Responsibility |
| --- | --- |
| `config.py` | TOML validation, path resolution, explicit CLI overrides, policy bounds |
| `corpus.py` | Safe source expansion, UTF-8 decoding, format-aware value extraction, occurrence indexing |
| `fonts.py` | Font signature checks, OpenType face loading, metadata/cmap extraction, blank-outline checks |
| `routes.py` | First-match fallback routing, default-ignorable handling, policy-ready result model |
| `report.py` | Privacy-bounded JSON schema, terminal output, searchable self-contained HTML |
| `sarif.py` | SARIF 2.1.0 rules and localization source annotations |
| `subset.py` | Per-route fontTools subsetting, CSS, hashes, and manifest |
| `cli.py` | Exit-code contract and user-facing commands |

## Determinism

For the same source bytes, font bytes, configuration, GlyphRoute version, and Python/fontTools versions:

- source paths are sorted;
- character routes are sorted by Unicode scalar value;
- fallback selection is first-match by configured order;
- reports do not depend on terminal width;
- subset manifests use stable filenames, sorted Unicode ranges, byte sizes, and SHA-256 hashes.

`generatedAt` is the only intentionally time-varying JSON/HTML field.

## Privacy boundary

The in-memory corpus sees source text because it must extract characters. Persisted reports contain only:

- each unique Unicode scalar;
- aggregate occurrence counts;
- up to five relative source positions and structured locations;
- selected font metadata and hashes.

The report schema explicitly asserts that full source strings, absolute roots, and font bytes are excluded. A custom downstream consumer must preserve that boundary.

## Trust boundary

Font parsing is not a sandbox. Font files are complex binary input and fontTools is a parser, not a security isolation layer. Run untrusted fonts in a disposable container or VM. The GitHub Action executes inside the caller's runner and has only the permissions granted by that workflow.

## Why scalar routing, not shaping

An application's fallback decision often begins with Unicode coverage, but final rendering also depends on script shaping, OpenType features, variation sequences, locale, engine, and platform. v0.1.0 intentionally produces strong evidence about `cmap` coverage and blank mapped outlines without claiming rendering certification.

Future shaping-engine adapters are planned as additive checks; they will not silently change the current deterministic route semantics.
