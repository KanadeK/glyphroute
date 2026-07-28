from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fontTools.ttLib import TTFont

from glyphroute.config import load_settings
from glyphroute.report import result_to_dict, terminal_report, write_html, write_json
from glyphroute.routes import scan
from glyphroute.sarif import sarif_dict, write_sarif
from glyphroute.subset import build_subsets

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class ReportAndSubsetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.clean = scan(load_settings(EXAMPLES / "glyphroute.toml"))
        cls.risk = scan(load_settings(EXAMPLES / "glyphroute-risk.toml"))

    def test_result_dict_has_stable_schema_and_privacy_contract(self) -> None:
        data = result_to_dict(self.risk)
        self.assertEqual(data["schemaVersion"], "1.0")
        self.assertFalse(data["privacy"]["sourceTextIncluded"])
        self.assertFalse(data["privacy"]["absoluteRootIncluded"])
        self.assertNotIn(str(EXAMPLES.resolve()), json.dumps(data))
        self.assertEqual(data["summary"]["missingUnique"], 1)
        self.assertTrue(any(item["name"] == "Han" for item in data["scripts"]))

    def test_terminal_report_leads_with_status_and_positions(self) -> None:
        clean = terminal_report(self.clean)
        risk = terminal_report(self.risk)
        colored = terminal_report(self.clean, color=True)
        self.assertTrue(clean.startswith("GlyphRoute PASS"))
        self.assertIn("GlyphRoute FAIL", risk)
        self.assertIn("locales/risk/broken.json", risk)
        self.assertIn("\x1b[32mPASS", colored)

    def test_writers_create_json_html_and_sarif(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_json(self.risk, root / "nested" / "report.json")
            write_html(self.risk, root / "report.html")
            write_sarif(self.risk, root / "report.sarif")
            data = json.loads((root / "nested" / "report.json").read_text())
            html = (root / "report.html").read_text(encoding="utf-8")
            sarif = json.loads((root / "report.sarif").read_text())
            self.assertEqual(data["summary"]["blankUnique"], 1)
            self.assertIn("Character evidence", html)
            self.assertIn("COMPASS", html)
            self.assertEqual(sarif["version"], "2.1.0")

    def test_sarif_contains_rules_locations_and_fallback_budget(self) -> None:
        result = scan(load_settings(EXAMPLES / "glyphroute-risk.toml", max_fallback_override=1))
        data = sarif_dict(result)
        rules = {item["ruleId"] for item in data["runs"][0]["results"]}
        self.assertEqual(rules, {"GR001", "GR002", "GR003"})
        missing = next(item for item in data["runs"][0]["results"] if item["ruleId"] == "GR001")
        self.assertEqual(
            missing["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
            "locales/risk/broken.json",
        )

    def test_ttf_subset_manifest_css_and_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            css = root / "fonts.css"
            manifest = build_subsets(self.clean, root / "fonts", flavor="ttf", css_path=css)
            self.assertEqual(len(manifest["artifacts"]), 3)
            self.assertIn("@font-face", css.read_text(encoding="utf-8"))
            self.assertTrue((root / "fonts" / "glyphroute-subsets.json").is_file())
            for artifact in manifest["artifacts"]:
                path = root / "fonts" / artifact["file"]
                self.assertEqual(len(artifact["sha256"]), 64)
                self.assertLess(path.stat().st_size, 10_000)
                font = TTFont(path)
                self.assertTrue(font.getBestCmap())
                font.close()

    def test_subset_without_css_and_empty_route_font(self) -> None:
        result = scan(load_settings(EXAMPLES / "glyphroute.toml"))
        result.routes = [route for route in result.routes if route.font_index in {0, 1}]
        with tempfile.TemporaryDirectory() as directory:
            manifest = build_subsets(result, Path(directory), flavor="ttf", css_path=None)
            self.assertEqual(len(manifest["artifacts"]), 2)


if __name__ == "__main__":
    unittest.main()
