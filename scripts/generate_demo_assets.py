#!/usr/bin/env python3
"""Generate tiny, original fonts and localization fixtures for demos and tests."""

from __future__ import annotations

import json
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "examples" / "fonts"


def build_font(
    output: Path,
    *,
    family: str,
    codepoints: set[int],
    blank: set[int] | None = None,
) -> None:
    blank = blank or set()
    builder = FontBuilder(1000, isTTF=True)
    glyph_order = [".notdef", *[_glyph_name(value) for value in sorted(codepoints)]]
    builder.setupGlyphOrder(glyph_order)
    builder.setupCharacterMap({value: _glyph_name(value) for value in sorted(codepoints)})

    glyphs = {".notdef": _box_glyph(notdef=True)}
    metrics = {".notdef": (620, 40)}
    for value in sorted(codepoints):
        name = _glyph_name(value)
        glyphs[name] = _empty_glyph() if value in blank or value == 0x20 else _box_glyph()
        metrics[name] = (340 if value == 0x20 else 620, 40)

    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=820, descent=-180)
    builder.setupOS2(
        sTypoAscender=820,
        sTypoDescender=-180,
        usWinAscent=820,
        usWinDescent=180,
        sxHeight=500,
        sCapHeight=700,
        achVendID="GLYR",
    )
    builder.setupNameTable(
        {
            "familyName": family,
            "styleName": "Regular",
            "uniqueFontIdentifier": f"GlyphRoute Demo {family} 1.000",
            "fullName": family,
            "psName": family.replace(" ", ""),
            "version": "Version 1.000",
            "licenseDescription": "MIT License; generated solely for the GlyphRoute demo.",
            "licenseInfoURL": "https://github.com/KanadeK/glyphroute/blob/main/LICENSE",
        }
    )
    builder.setupPost()
    builder.setupMaxp()
    builder.setupHead(created=3_800_000_000, modified=3_800_000_000)
    output.parent.mkdir(parents=True, exist_ok=True)
    builder.save(output)


def _box_glyph(*, notdef: bool = False):
    pen = TTGlyphPen(None)
    pen.moveTo((60, 0))
    pen.lineTo((560, 0))
    pen.lineTo((560, 700))
    pen.lineTo((60, 700))
    pen.closePath()
    pen.moveTo((130, 80))
    pen.lineTo((130, 620))
    pen.lineTo((490, 620))
    pen.lineTo((490, 80))
    pen.closePath()
    if notdef:
        pen.moveTo((180, 180))
        pen.lineTo((440, 520))
        pen.lineTo((400, 560))
        pen.lineTo((140, 220))
        pen.closePath()
    return pen.glyph()


def _empty_glyph():
    return TTGlyphPen(None).glyph()


def _glyph_name(value: int) -> str:
    return f"uni{value:04X}" if value <= 0xFFFF else f"u{value:06X}"


def write_locales() -> None:
    clean = ROOT / "examples" / "locales" / "clean"
    risk = ROOT / "examples" / "locales" / "risk"
    clean.mkdir(parents=True, exist_ok=True)
    risk.mkdir(parents=True, exist_ok=True)
    (clean / "en.json").write_text(
        json.dumps(
            {
                "menu": {"play": "Start", "settings": "Settings"},
                "welcome": "Hello, world!",
                "status": "Ready ✓",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (clean / "zh-CN.json").write_text(
        json.dumps(
            {
                "menu": {"play": "开始", "settings": "设置"},
                "welcome": "你好\uff0c世界\uff01",
                "status": "准备完成 ✓",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (risk / "broken.json").write_text(
        json.dumps(
            {
                "achievement": "航向未知 🧭",
                "warning": "Danger ☠",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    ascii_printable = set(range(0x20, 0x7F))
    cjk = {ord(char) for char in "开始设置你好\uff0c世界\uff01准备完成航向未知"}
    symbols = {ord("✓"), ord("★"), ord("☠")}
    build_font(
        FONT_DIR / "RouteSans.ttf",
        family="Route Sans Demo",
        codepoints=ascii_printable,
    )
    build_font(
        FONT_DIR / "RouteCJK.ttf",
        family="Route CJK Demo",
        codepoints=cjk,
    )
    build_font(
        FONT_DIR / "RouteSymbols.ttf",
        family="Route Symbols Demo",
        codepoints=symbols,
        blank={ord("☠")},
    )
    write_locales()
    print("Generated deterministic demo fonts and locales.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
