from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from glyphroute.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class CliTests(unittest.TestCase):
    def run_cli(self, args: list[str]) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = main(args)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_no_command_returns_usage_exit(self) -> None:
        status, output, _ = self.run_cli([])
        self.assertEqual(status, 2)
        self.assertIn("Trace real copy", output)

    def test_clean_and_risky_scans_use_ci_exit_codes(self) -> None:
        clean, clean_out, _ = self.run_cli(["scan", "--config", str(EXAMPLES / "glyphroute.toml")])
        risk, risk_out, _ = self.run_cli(
            ["scan", "--config", str(EXAMPLES / "glyphroute-risk.toml")]
        )
        self.assertEqual(clean, 0)
        self.assertEqual(risk, 1)
        self.assertIn("PASS", clean_out)
        self.assertIn("MISSING", risk_out)

    def test_scan_writes_all_report_formats_and_quiet(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            status, output, error = self.run_cli(
                [
                    "scan",
                    "--config",
                    str(EXAMPLES / "glyphroute-risk.toml"),
                    "--fail-on",
                    "never",
                    "--json",
                    str(root / "report.json"),
                    "--html",
                    str(root / "report.html"),
                    "--sarif",
                    str(root / "report.sarif"),
                    "--quiet",
                ]
            )
            self.assertEqual((status, output, error), (0, "", ""))
            self.assertTrue((root / "report.html").is_file())
            self.assertEqual(
                json.loads((root / "report.json").read_text())["summary"]["missingUnique"],
                1,
            )

    def test_subset_refuses_failed_scan_without_override(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            status, _, error = self.run_cli(
                [
                    "subset",
                    "--config",
                    str(EXAMPLES / "glyphroute-risk.toml"),
                    "--output-dir",
                    directory,
                ]
            )
            self.assertEqual(status, 2)
            self.assertIn("scan policy failed", error)

    def test_subset_builds_clean_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            status, output, error = self.run_cli(
                [
                    "subset",
                    "--config",
                    str(EXAMPLES / "glyphroute.toml"),
                    "--output-dir",
                    str(root / "fonts"),
                    "--css",
                    str(root / "fonts.css"),
                ]
            )
            self.assertEqual(status, 0, error)
            self.assertIn("Built 3 subsets", output)
            self.assertTrue((root / "fonts.css").is_file())

    def test_inspect_terminal_and_json(self) -> None:
        font = str(EXAMPLES / "fonts" / "RouteSans.ttf")
        status, output, _ = self.run_cli(["inspect", font])
        self.assertEqual(status, 0)
        self.assertIn("Route Sans Demo", output)
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "font.json"
            status, _, _ = self.run_cli(["inspect", font, "--json", str(destination)])
            self.assertEqual(status, 0)
            self.assertEqual(json.loads(destination.read_text())[0]["family"], "Route Sans Demo")

    def test_init_and_errors_are_actionable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "glyphroute.toml"
            status, output, _ = self.run_cli(["init", "--output", str(destination)])
            self.assertEqual(status, 0)
            self.assertIn("Created", output)
            status, _, error = self.run_cli(["init", "--output", str(destination)])
            self.assertEqual(status, 2)
            self.assertIn("refusing to overwrite", error)
        status, _, error = self.run_cli(
            ["scan", "--source", "missing.txt", "--font", "missing.ttf"]
        )
        self.assertEqual(status, 2)
        self.assertIn("matched no", error)


if __name__ == "__main__":
    unittest.main()
