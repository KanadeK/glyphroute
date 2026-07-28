"""Core character-to-font routing engine."""

from __future__ import annotations

import unicodedata

from glyphroute.config import ScanSettings
from glyphroute.corpus import collect_corpus
from glyphroute.fonts import blank_codepoints, load_font
from glyphroute.model import CharacterRoute, CorpusCharacter, ScanResult, Status
from glyphroute.unicode_data import is_default_ignored, script_name, unicode_name


def scan(settings: ScanSettings) -> ScanResult:
    """Scan real copy through an ordered font chain."""

    corpus = collect_corpus(
        settings.root,
        settings.sources,
        settings.exclude,
        normalization=settings.normalization,
        include_keys=settings.include_keys,
        max_file_size=settings.max_file_size,
    )
    fonts = [load_font(spec, index) for index, spec in enumerate(settings.fonts)]
    visible_candidates = {
        codepoint
        for codepoint, item in corpus.characters.items()
        if _requires_outline(item.character)
        and codepoint not in settings.ignore_codepoints
        and not is_default_ignored(codepoint)
    }
    blanks = [blank_codepoints(font, visible_candidates & set(font.codepoints)) for font in fonts]

    routes: list[CharacterRoute] = []
    for codepoint, item in sorted(corpus.characters.items()):
        if codepoint in settings.ignore_codepoints or is_default_ignored(codepoint):
            routes.append(
                _route(
                    item,
                    codepoint,
                    "ignored",
                    None,
                    None,
                    None,
                    None,
                )
            )
            continue

        selected = next(
            (index for index, font in enumerate(fonts) if codepoint in font.codepoints),
            None,
        )
        if selected is None:
            routes.append(_route(item, codepoint, "missing", None, None, None, None))
            continue

        font = fonts[selected]
        status: Status = (
            "blank"
            if codepoint in blanks[selected]
            else ("primary" if selected == 0 else "fallback")
        )
        routes.append(
            _route(
                item,
                codepoint,
                status,
                selected,
                font.id,
                font.label,
                font.cmap.get(codepoint),
            )
        )

    warnings = [*corpus.warnings]
    if len(fonts) > 1:
        assigned = {route.font_index for route in routes if route.font_index is not None}
        for index, font in enumerate(fonts):
            if index not in assigned:
                warnings.append(f"font is never selected by this corpus: {font.label}")
    return ScanResult(
        root=settings.root,
        sources=corpus.files,
        fonts=fonts,
        routes=routes,
        warnings=warnings,
        policy=settings.policy,
        normalization=settings.normalization,
        include_keys=settings.include_keys,
    )


def _route(
    item: CorpusCharacter,
    codepoint: int,
    status: Status,
    font_index: int | None,
    font_id: str | None,
    font_label: str | None,
    glyph_name: str | None,
) -> CharacterRoute:
    character = item.character
    return CharacterRoute(
        character=character,
        codepoint=codepoint,
        name=unicode_name(character),
        category=unicodedata.category(character),
        script=script_name(character),
        occurrences=item.occurrences,
        status=status,
        font_index=font_index,
        font_id=font_id,
        font_label=font_label,
        glyph_name=glyph_name,
        samples=list(item.samples),
    )


def _requires_outline(character: str) -> bool:
    category = unicodedata.category(character)
    return not category.startswith(("C", "Z"))
