from __future__ import annotations

import unittest

from glyphroute.model import display_character
from glyphroute.unicode_data import (
    codepoint_label,
    is_default_ignored,
    parse_codepoint_token,
    script_name,
    unicode_name,
)


class UnicodeDataTests(unittest.TestCase):
    def test_codepoint_label_uses_minimum_four_digits(self) -> None:
        self.assertEqual(codepoint_label(0x41), "U+0041")
        self.assertEqual(codepoint_label(0x1F9ED), "U+1F9ED")

    def test_script_buckets_cover_common_locales(self) -> None:
        self.assertEqual(script_name("A"), "Latin")
        self.assertEqual(script_name("你"), "Han")
        self.assertEqual(script_name("あ"), "Hiragana")
        self.assertEqual(script_name("한"), "Hangul")
        self.assertEqual(script_name("🧭"), "Emoji & symbols")

    def test_categories_cover_marks_numbers_and_punctuation(self) -> None:
        self.assertEqual(script_name("\u0301"), "Combining marks")
        self.assertEqual(script_name("7"), "Numbers")
        self.assertEqual(script_name("!"), "Punctuation")

    def test_unnamed_scalar_has_stable_name(self) -> None:
        self.assertEqual(unicode_name("\u0378"), "<unnamed>")

    def test_default_ignorables(self) -> None:
        self.assertTrue(is_default_ignored(ord("\n")))
        self.assertTrue(is_default_ignored(0x200D))
        self.assertTrue(is_default_ignored(0xFE0F))
        self.assertFalse(is_default_ignored(ord("A")))

    def test_parse_single_and_range_tokens(self) -> None:
        self.assertEqual(parse_codepoint_token("U+0041"), {0x41})
        self.assertEqual(parse_codepoint_token("0x41"), {0x41})
        self.assertEqual(parse_codepoint_token("U+0041-U+0043"), {0x41, 0x42, 0x43})

    def test_parse_rejects_invalid_tokens(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid codepoint"):
            parse_codepoint_token("U+NOPE")
        with self.assertRaisesRegex(ValueError, "descending"):
            parse_codepoint_token("U+0042-U+0041")
        with self.assertRaisesRegex(ValueError, "invalid Unicode scalar"):
            parse_codepoint_token("U+D800")
        with self.assertRaisesRegex(ValueError, "too large"):
            parse_codepoint_token("U+0000-U+10FFFF")

    def test_display_character_names_invisible_values(self) -> None:
        self.assertEqual(display_character(" "), "␠")
        self.assertEqual(display_character("\u200d"), "ZWJ")
        self.assertEqual(display_character("A"), "A")


if __name__ == "__main__":
    unittest.main()
