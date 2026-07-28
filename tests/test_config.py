from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from glyphroute.config import ConfigurationError, load_settings, write_default_config


class ConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "font.ttf").write_bytes(b"font")
        (self.root / "copy.txt").write_text("copy", encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write(self, body: str) -> Path:
        path = self.root / "glyphroute.toml"
        path.write_text(body, encoding="utf-8")
        return path

    def test_loads_relative_paths_and_policy(self) -> None:
        path = self.write(
            """
version = 1
[scan]
sources = ["copy.txt"]
ignore = ["U+0041-U+0042"]
[policy]
fail_on = "missing"
max_fallback_percent = 12.5
[[fonts]]
path = "font.ttf"
label = "Primary"
"""
        )
        settings = load_settings(path)
        self.assertEqual(settings.root, self.root)
        self.assertEqual(settings.fonts[0].path, self.root / "font.ttf")
        self.assertEqual(settings.policy.fail_on, "missing")
        self.assertEqual(settings.policy.max_fallback_percent, 12.5)
        self.assertEqual(settings.ignore_codepoints, {0x41, 0x42})

    def test_cli_overrides_config(self) -> None:
        path = self.write(
            """
[scan]
sources = ["old.txt"]
[policy]
fail_on = "missing"
[[fonts]]
path = "old.ttf"
"""
        )
        settings = load_settings(
            path,
            source_overrides=["copy.txt"],
            font_overrides=["Friendly=font.ttf#2"],
            include_keys_override=True,
            fail_on_override="never",
            max_fallback_override=50,
        )
        self.assertEqual(settings.sources, ["copy.txt"])
        self.assertEqual(settings.fonts[0].label, "Friendly")
        self.assertEqual(settings.fonts[0].face_index, 2)
        self.assertTrue(settings.include_keys)
        self.assertEqual(settings.policy.fail_on, "never")

    def test_rejects_missing_sources_fonts_and_bad_values(self) -> None:
        with self.assertRaisesRegex(ConfigurationError, "no sources"):
            load_settings(self.write("[[fonts]]\npath='font.ttf'\n"))
        with self.assertRaisesRegex(ConfigurationError, "no fonts"):
            load_settings(self.write("[scan]\nsources=['copy.txt']\n"))
        with self.assertRaisesRegex(ConfigurationError, "normalization"):
            load_settings(
                self.write(
                    "[scan]\nsources=['copy.txt']\nnormalization='BAD'\n"
                    "[[fonts]]\npath='font.ttf'\n"
                )
            )
        with self.assertRaisesRegex(ConfigurationError, "between 0 and 100"):
            load_settings(
                self.write(
                    "[scan]\nsources=['copy.txt']\n"
                    "[policy]\nmax_fallback_percent=101\n"
                    "[[fonts]]\npath='font.ttf'\n"
                )
            )

    def test_rejects_unsupported_version_and_bad_codepoint(self) -> None:
        with self.assertRaisesRegex(ConfigurationError, "unsupported"):
            load_settings(self.write("version=2"))
        with self.assertRaisesRegex(ConfigurationError, "invalid codepoint"):
            load_settings(
                self.write(
                    "[scan]\nsources=['copy.txt']\nignore=['wat']\n[[fonts]]\npath='font.ttf'\n"
                )
            )

    def test_default_config_write_refuses_overwrite(self) -> None:
        output = self.root / "new.toml"
        write_default_config(output)
        self.assertIn("max_fallback_percent", output.read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ConfigurationError, "refusing"):
            write_default_config(output)
        write_default_config(output, force=True)


if __name__ == "__main__":
    unittest.main()
