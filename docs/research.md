# Opportunity research

Research date: 2026-07-28.

## Problem signal

Missing-glyph and fallback failures recur across terminals, PDF generators, game engines, and multilingual applications. Existing font utilities commonly answer one of two questions:

1. “What glyphs/features are inside this font?”
2. “Which characters appear on this web page, and can I subset a font for them?”

The underserved workflow is repository-first: “Given the strings we are about to ship and the exact ordered font chain, which face will render each character, which characters are still broken, where do they originate, and can CI stop the release?”

## Adjacent projects reviewed

| Project | Evidence-backed scope | Differentiation decision |
| --- | --- | --- |
| [Google Fonts FontReport](https://github.com/googlefonts/fontreport) | Generates text/PDF reports for a font's Unicode coverage and OpenType features | Reuse none; GlyphRoute evaluates an external copy corpus across multiple faces |
| [Font Glyph Checker](https://github.com/toktaro/FontGlyphChecker) | Browser viewer for glyphs inside one uploaded font | Avoid another font-grid UI; lead with source evidence and CI |
| [font-coverage](https://github.com/blueset/font-coverage) | Web tool for codepoint/glyph coverage of a font | Add ordered routing, occurrence weighting, policy, and source positions |
| [glyphhanger](https://github.com/zachleat/glyphhanger) | Finds Unicode ranges used on web pages and subsets web fonts | Support repository localization formats and avoid a browser crawl dependency |
| [fontTools](https://fonttools.readthedocs.io/) | Maintained Python font manipulation utilities including subsetting | Use as the font engine rather than reimplementing OpenType closure |

## Selected wedge

GlyphRoute v0.1.0 combines five pieces that are individually understandable but rarely delivered together:

- format-aware real-copy extraction;
- ordered multi-font routing;
- mapped-but-blank outline detection;
- review and CI evidence (HTML/JSON/SARIF);
- subsets based on the selected route, not merely all text.

This creates an immediate demo, a deterministic CLI contract, a useful GitHub Action, and a credible roadmap without depending on a hosted service.

## Star and discovery thesis

The project is designed for discoverability, not guaranteed popularity:

- The failure is visually universal: `□`.
- The README demonstrates one clean and two broken cases in under a minute.
- Users can adopt only the CLI, only SARIF, or only subsetting.
- Localization, fonts, Unicode, games, web apps, and design systems provide several authentic discovery communities.
- The core is local and testable; issue contributors can add input formats, engine adapters, script classifications, and fixtures.

No honest project can promise stars. The release should be promoted with a short before/after terminal capture, the live HTML artifact, and concrete integration examples—not generic “AI-powered” claims.

## Risks deliberately bounded

- Scalar coverage is not shaping correctness.
- Font parsing handles untrusted binary input and is not a sandbox.
- Font licenses remain attached to originals and subsets.
- A large universal fallback can hide design inconsistency, so fallback pressure stays visible.
