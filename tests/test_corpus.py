from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from glyphroute.corpus import (
    CorpusError,
    collect_corpus,
    expand_sources,
    extract_segments,
)


class CorpusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_json_extracts_values_and_optional_keys(self) -> None:
        path = self.root / "en.json"
        raw = '{"button": "Play", "nested": ["Ready"]}'
        values = extract_segments(path, raw, False)
        keyed = extract_segments(path, raw, True)
        self.assertEqual([item.text for item in values], ["Play", "Ready"])
        self.assertIn("button", [item.text for item in keyed])
        self.assertIn("$.nested[0]", [item.location for item in keyed])

    def test_toml_csv_and_tsv_are_supported(self) -> None:
        toml_values = extract_segments(self.root / "a.toml", 'title = "Hello"', False)
        csv_values = extract_segments(self.root / "a.csv", "Hello,世界\n", False)
        tsv_values = extract_segments(self.root / "a.tsv", "A\tB\n", False)
        self.assertEqual([item.text for item in toml_values], ["Hello"])
        self.assertEqual([item.text for item in csv_values], ["Hello", "世界"])
        self.assertEqual([item.text for item in tsv_values], ["A", "B"])

    def test_po_extracts_translations_by_default(self) -> None:
        raw = 'msgid "Play"\nmsgstr "开始"\n\nmsgid "Ready"\nmsgstr ""\n"准备"\n'
        values = extract_segments(self.root / "a.po", raw, False)
        keyed = extract_segments(self.root / "a.po", raw, True)
        self.assertEqual([item.text for item in values], ["开始", "准备"])
        self.assertIn("Play", [item.text for item in keyed])

    def test_properties_and_apple_strings(self) -> None:
        properties = extract_segments(
            self.root / "a.properties", "# note\nplay = Start\nready: Ready\n", False
        )
        apple = extract_segments(
            self.root / "a.strings", '"play" = "Start";\n"quote" = "Say \\"Hi\\"";', True
        )
        self.assertEqual([item.text for item in properties], ["Start", "Ready"])
        self.assertEqual([item.text for item in apple], ["play", "Start", "quote", 'Say "Hi"'])

    def test_yaml_conservative_extraction(self) -> None:
        raw = "menu:\n  play: 开始\n  items:\n    - One\n    - 'Two'\n"
        values = extract_segments(self.root / "a.yaml", raw, False)
        self.assertEqual([item.text for item in values], ["开始", "One", "Two"])

    def test_markdown_removes_code_and_keeps_labels(self) -> None:
        raw = "# Welcome\n[Open docs](https://example.com)\n`not-visible`\n```sh\nhidden\n```\n"
        text = extract_segments(self.root / "a.md", raw, False)[0].text
        self.assertIn("Welcome", text)
        self.assertIn("Open docs", text)
        self.assertNotIn("example.com", text)
        self.assertNotIn("not-visible", text)
        self.assertNotIn("hidden", text)

    def test_expand_sources_is_recursive_sorted_and_excluded(self) -> None:
        (self.root / "locales" / "skip").mkdir(parents=True)
        (self.root / "locales" / "b.json").write_text('{"x":"B"}', encoding="utf-8")
        (self.root / "locales" / "a.txt").write_text("A", encoding="utf-8")
        (self.root / "locales" / "raw.bin").write_bytes(b"A")
        (self.root / "locales" / "skip" / "x.json").write_text('{"x":"X"}', encoding="utf-8")
        paths = expand_sources(self.root, ["locales"], ["**/skip/**"])
        self.assertEqual([path.name for path in paths], ["a.txt", "b.json"])

    def test_collect_tracks_occurrences_without_full_strings(self) -> None:
        path = self.root / "copy.json"
        path.write_text(json.dumps({"a": "ABA"}), encoding="utf-8")
        corpus = collect_corpus(
            self.root,
            ["copy.json"],
            [],
            normalization="NFC",
            include_keys=False,
            max_file_size=1000,
        )
        self.assertEqual(corpus.characters[ord("A")].occurrences, 2)
        sample = corpus.characters[ord("B")].samples[0]
        self.assertEqual(sample.path, "copy.json")
        self.assertEqual(sample.location, "$.a")

    def test_collect_normalizes_decomposed_copy(self) -> None:
        (self.root / "copy.txt").write_text("e\u0301", encoding="utf-8")
        corpus = collect_corpus(
            self.root,
            ["copy.txt"],
            [],
            normalization="NFC",
            include_keys=False,
            max_file_size=1000,
        )
        self.assertIn(ord("é"), corpus.characters)
        self.assertNotIn(ord("\u0301"), corpus.characters)

    def test_invalid_utf8_and_empty_match_are_errors(self) -> None:
        (self.root / "bad.txt").write_bytes(b"\xff")
        with self.assertRaisesRegex(CorpusError, "not valid UTF-8"):
            collect_corpus(
                self.root,
                ["bad.txt"],
                [],
                normalization="NFC",
                include_keys=False,
                max_file_size=1000,
            )
        with self.assertRaisesRegex(CorpusError, "matched no"):
            collect_corpus(
                self.root,
                ["missing/**/*.json"],
                [],
                normalization="NFC",
                include_keys=False,
                max_file_size=1000,
            )

    def test_large_files_are_skipped_with_clear_terminal_error(self) -> None:
        (self.root / "large.txt").write_text("too large", encoding="utf-8")
        with self.assertRaisesRegex(CorpusError, "all matched"):
            collect_corpus(
                self.root,
                ["large.txt"],
                [],
                normalization="NFC",
                include_keys=False,
                max_file_size=2,
            )


if __name__ == "__main__":
    unittest.main()
