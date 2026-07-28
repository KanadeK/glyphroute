from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from glyphroute.config import FontSpec, load_settings
from glyphroute.fonts import FontError, blank_codepoints, load_font
from glyphroute.routes import scan

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class FontAndRouteTests(unittest.TestCase):
    def test_load_font_reads_metadata_cmap_and_hash(self) -> None:
        metadata = load_font(FontSpec(EXAMPLES / "fonts" / "RouteSans.ttf"), 0)
        self.assertEqual(metadata.family, "Route Sans Demo")
        self.assertEqual(metadata.style, "Regular")
        self.assertIn(ord("A"), metadata.codepoints)
        self.assertEqual(len(metadata.sha256), 64)
        self.assertIn("MIT License", metadata.license_text)

    def test_load_font_rejects_missing_and_non_font_files(self) -> None:
        with self.assertRaisesRegex(FontError, "does not exist"):
            load_font(FontSpec(EXAMPLES / "fonts" / "missing.ttf"), 0)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.ttf"
            path.write_text("not a font", encoding="utf-8")
            with self.assertRaisesRegex(FontError, "cannot open font"):
                load_font(FontSpec(path), 0)

    def test_blank_outline_detection_is_targeted(self) -> None:
        metadata = load_font(FontSpec(EXAMPLES / "fonts" / "RouteSymbols.ttf"), 0)
        blanks = blank_codepoints(metadata, {ord("☠"), ord("✓"), ord("A")})
        self.assertEqual(blanks, {ord("☠")})

    def test_clean_fixture_passes_with_expected_fallback_route(self) -> None:
        result = scan(load_settings(EXAMPLES / "glyphroute.toml"))
        self.assertTrue(result.passed)
        self.assertFalse(result.missing)
        self.assertFalse(result.blank)
        check = next(route for route in result.routes if route.character == "✓")
        self.assertEqual(check.status, "fallback")
        self.assertEqual(check.font_label, "Symbol fallback")
        self.assertGreater(result.fallback_percent, 0)

    def test_risky_fixture_reports_missing_and_blank(self) -> None:
        result = scan(load_settings(EXAMPLES / "glyphroute-risk.toml"))
        self.assertFalse(result.passed)
        self.assertEqual([route.character for route in result.missing], ["🧭"])
        self.assertEqual([route.character for route in result.blank], ["☠"])
        self.assertEqual(result.summary()["missingOccurrences"], 1)
        self.assertEqual(result.summary()["blankOccurrences"], 1)

    def test_fail_on_missing_allows_blank_but_not_missing(self) -> None:
        settings = load_settings(EXAMPLES / "glyphroute-risk.toml", fail_on_override="missing")
        result = scan(settings)
        self.assertFalse(result.passed)
        result.routes = [route for route in result.routes if route.character != "🧭"]
        self.assertTrue(result.passed)

    def test_never_policy_still_reports_findings(self) -> None:
        result = scan(load_settings(EXAMPLES / "glyphroute-risk.toml", fail_on_override="never"))
        self.assertTrue(result.passed)
        self.assertEqual(len(result.missing), 1)
        self.assertEqual(len(result.blank), 1)

    def test_fallback_budget_is_occurrence_based(self) -> None:
        result = scan(
            load_settings(
                EXAMPLES / "glyphroute.toml",
                max_fallback_override=1,
            )
        )
        self.assertFalse(result.passed)
        self.assertGreater(result.fallback_occurrences, 1)

    def test_user_ignore_turns_missing_character_into_ignored(self) -> None:
        settings = load_settings(EXAMPLES / "glyphroute-risk.toml")
        settings.ignore_codepoints.add(ord("🧭"))
        result = scan(settings)
        route = next(item for item in result.routes if item.character == "🧭")
        self.assertEqual(route.status, "ignored")
        self.assertFalse(result.missing)
        self.assertFalse(result.passed)  # blank glyph remains

    def test_default_control_characters_are_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "copy.txt"
            source.write_text("A\nB", encoding="utf-8")
            settings = load_settings(EXAMPLES / "glyphroute.toml")
            settings.sources = [source.as_posix()]
            result = scan(settings)
            newline = next(route for route in result.routes if route.character == "\n")
            self.assertEqual(newline.status, "ignored")

    def test_unused_font_adds_warning(self) -> None:
        settings = load_settings(EXAMPLES / "glyphroute.toml")
        settings.sources = ["locales/clean/en.json"]
        result = scan(settings)
        self.assertTrue(any("font is never selected" in warning for warning in result.warnings))


if __name__ == "__main__":
    unittest.main()
