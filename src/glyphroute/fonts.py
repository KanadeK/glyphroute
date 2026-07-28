"""OpenType loading, metadata extraction, and outline validation."""

from __future__ import annotations

import hashlib
from typing import Any

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont, TTLibError

from glyphroute.config import FontSpec
from glyphroute.model import FontMetadata


class FontError(ValueError):
    """Raised when a configured font cannot be inspected."""


def load_font(spec: FontSpec, order: int) -> FontMetadata:
    path = spec.path
    if not path.is_file():
        raise FontError(f"font does not exist: {path}")
    try:
        signature = path.read_bytes()[:4]
    except OSError as exc:
        raise FontError(f"cannot read font {path}: {exc}") from exc
    if signature not in {b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"wOFF", b"wOF2"}:
        raise FontError(f"cannot open font {path}: unsupported or corrupt signature")
    try:
        font = TTFont(path, fontNumber=spec.face_index, lazy=True)
    except (OSError, TTLibError) as exc:
        raise FontError(f"cannot open font {path}: {exc}") from exc
    try:
        cmap = font.getBestCmap() or {}
        if not cmap:
            raise FontError(f"font has no Unicode cmap: {path}")
        family = _name(font, 16) or _name(font, 1) or path.stem
        style = _name(font, 17) or _name(font, 2) or "Regular"
        postscript = _name(font, 6)
        version = _name(font, 5)
        license_text = _compact(_name(font, 13), 240)
        license_url = _name(font, 14)
        label = spec.label or f"{family} {style}".strip()
        axes = tuple(
            f"{axis.axisTag}:{axis.minValue:g}..{axis.maxValue:g} default={axis.defaultValue:g}"
            for axis in getattr(font.get("fvar"), "axes", [])
        )
        glyph_count = int(getattr(font.get("maxp"), "numGlyphs", len(font.getGlyphOrder())))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        identifier = f"font-{order + 1}"
        return FontMetadata(
            id=identifier,
            label=label,
            path=path.as_posix(),
            face_index=spec.face_index,
            family=family,
            style=style,
            postscript_name=postscript,
            version=version,
            license_text=license_text,
            license_url=license_url,
            sha256=digest,
            file_size=path.stat().st_size,
            glyph_count=glyph_count,
            codepoints=frozenset(cmap),
            cmap=dict(cmap),
            axes=axes,
        )
    finally:
        font.close()


def blank_codepoints(font: FontMetadata, codepoints: set[int]) -> set[int]:
    """Return mapped scalars with no drawable outline, opening the face once."""

    candidates = {value for value in codepoints if value in font.cmap}
    if not candidates:
        return set()
    try:
        source = TTFont(font.path, fontNumber=font.face_index, lazy=True)
    except (OSError, TTLibError) as exc:
        raise FontError(f"cannot reopen font {font.path}: {exc}") from exc
    blank: set[int] = set()
    try:
        glyph_set = source.getGlyphSet()
        for codepoint in candidates:
            glyph_name = font.cmap[codepoint]
            try:
                glyph = glyph_set[glyph_name]
                pen = BoundsPen(glyph_set)
                glyph.draw(pen)
                if pen.bounds is None:
                    blank.add(codepoint)
            except (KeyError, TTLibError, AttributeError, TypeError):
                continue
    finally:
        source.close()
    return blank


def _name(font: TTFont, name_id: int) -> str:
    table: Any = font.get("name")
    if table is None:
        return ""
    preferred = table.getDebugName(name_id)
    return preferred.strip() if preferred else ""


def _compact(value: str, limit: int) -> str:
    normalized = " ".join(value.split())
    return normalized if len(normalized) <= limit else normalized[: limit - 1] + "…"
