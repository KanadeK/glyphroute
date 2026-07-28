"""Small, dependency-free Unicode classification helpers."""

from __future__ import annotations

import unicodedata

_SCRIPT_PREFIXES: tuple[tuple[str, str], ...] = (
    ("LATIN", "Latin"),
    ("GREEK", "Greek"),
    ("CYRILLIC", "Cyrillic"),
    ("ARABIC", "Arabic"),
    ("HEBREW", "Hebrew"),
    ("DEVANAGARI", "Devanagari"),
    ("BENGALI", "Bengali"),
    ("GURMUKHI", "Gurmukhi"),
    ("GUJARATI", "Gujarati"),
    ("ORIYA", "Odia"),
    ("TAMIL", "Tamil"),
    ("TELUGU", "Telugu"),
    ("KANNADA", "Kannada"),
    ("MALAYALAM", "Malayalam"),
    ("THAI", "Thai"),
    ("LAO", "Lao"),
    ("TIBETAN", "Tibetan"),
    ("MYANMAR", "Myanmar"),
    ("GEORGIAN", "Georgian"),
    ("ARMENIAN", "Armenian"),
    ("HANGUL", "Hangul"),
    ("HIRAGANA", "Hiragana"),
    ("KATAKANA", "Katakana"),
    ("BOPOMOFO", "Bopomofo"),
    ("CJK", "Han"),
    ("IDEOGRAPHIC", "Han"),
    ("YI ", "Yi"),
    ("ETHIOPIC", "Ethiopic"),
    ("CHEROKEE", "Cherokee"),
)


def codepoint_label(value: int) -> str:
    return f"U+{value:04X}"


def unicode_name(character: str) -> str:
    return unicodedata.name(character, "<unnamed>")


def script_name(character: str) -> str:
    """Return a practical script bucket for report aggregation."""

    value = ord(character)
    name = unicode_name(character)
    category = unicodedata.category(character)

    if 0x4E00 <= value <= 0x9FFF or 0x3400 <= value <= 0x4DBF:
        return "Han"
    if 0x1F000 <= value <= 0x1FAFF or 0x2600 <= value <= 0x27BF:
        return "Emoji & symbols"
    for prefix, script in _SCRIPT_PREFIXES:
        if name.startswith(prefix):
            return script
    if category.startswith("M"):
        return "Combining marks"
    if category.startswith("N"):
        return "Numbers"
    if category.startswith("P"):
        return "Punctuation"
    if category.startswith("S"):
        return "Symbols"
    if category.startswith("Z"):
        return "Separators"
    if category.startswith("C"):
        return "Format & control"
    return "Common / other"


def is_default_ignored(value: int) -> bool:
    """Ignore scalars that normally do not require an independent glyph."""

    return (
        value in {0x0009, 0x000A, 0x000D}
        or 0x0000 <= value <= 0x001F
        or 0x007F <= value <= 0x009F
        or value in {0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF}
        or 0x202A <= value <= 0x202E
        or 0x2066 <= value <= 0x2069
        or 0xFE00 <= value <= 0xFE0F
        or 0xE0100 <= value <= 0xE01EF
        or 0xE0000 <= value <= 0xE007F
    )


def parse_codepoint_token(token: str) -> set[int]:
    """Parse U+0041, 0x41, or U+0041-U+005A into a set."""

    cleaned = token.strip().upper().replace("0X", "U+")
    if "-" in cleaned:
        start_token, end_token = cleaned.split("-", 1)
        start = _parse_single(start_token)
        end = _parse_single(end_token)
        if start > end:
            raise ValueError(f"descending codepoint range: {token}")
        if end - start > 200_000:
            raise ValueError(f"codepoint range is too large: {token}")
        return set(range(start, end + 1))
    return {_parse_single(cleaned)}


def _parse_single(token: str) -> int:
    raw = token[2:] if token.startswith("U+") else token
    try:
        value = int(raw, 16)
    except ValueError as exc:
        raise ValueError(f"invalid codepoint: {token}") from exc
    if value < 0 or value > 0x10FFFF or 0xD800 <= value <= 0xDFFF:
        raise ValueError(f"invalid Unicode scalar: {token}")
    return value
