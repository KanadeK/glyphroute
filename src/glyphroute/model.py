"""Shared data models for scanning, reporting, and subsetting."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

Status = Literal["primary", "fallback", "missing", "blank", "ignored"]
FailPolicy = Literal["missing", "missing-or-blank", "never"]


@dataclass(frozen=True, slots=True)
class Occurrence:
    """One character occurrence without retaining the surrounding source text."""

    path: str
    line: int
    column: int
    location: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "line": self.line,
            "column": self.column,
            "location": self.location,
        }


@dataclass(slots=True)
class CorpusCharacter:
    """Aggregated occurrences for one Unicode scalar value."""

    character: str
    occurrences: int = 0
    samples: list[Occurrence] = field(default_factory=list)

    def add(self, occurrence: Occurrence, sample_limit: int = 5) -> None:
        self.occurrences += 1
        if len(self.samples) < sample_limit:
            self.samples.append(occurrence)


@dataclass(frozen=True, slots=True)
class FontMetadata:
    """Serializable information and cmap coverage for one font face."""

    id: str
    label: str
    path: str
    face_index: int
    family: str
    style: str
    postscript_name: str
    version: str
    license_text: str
    license_url: str
    sha256: str
    file_size: int
    glyph_count: int
    codepoints: frozenset[int]
    cmap: dict[int, str]
    axes: tuple[str, ...] = ()

    def public_dict(
        self, assigned_unique: int = 0, assigned_occurrences: int = 0
    ) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "path": self.path,
            "faceIndex": self.face_index,
            "family": self.family,
            "style": self.style,
            "postscriptName": self.postscript_name,
            "version": self.version,
            "license": self.license_text,
            "licenseUrl": self.license_url,
            "sha256": self.sha256,
            "fileSize": self.file_size,
            "glyphCount": self.glyph_count,
            "codepointCount": len(self.codepoints),
            "axes": list(self.axes),
            "assignedUnique": assigned_unique,
            "assignedOccurrences": assigned_occurrences,
        }


@dataclass(slots=True)
class CharacterRoute:
    """The selected font route and diagnostics for a corpus character."""

    character: str
    codepoint: int
    name: str
    category: str
    script: str
    occurrences: int
    status: Status
    font_index: int | None
    font_id: str | None
    font_label: str | None
    glyph_name: str | None
    samples: list[Occurrence]

    def to_dict(self) -> dict[str, Any]:
        return {
            "character": self.character,
            "display": display_character(self.character),
            "codepoint": f"U+{self.codepoint:04X}",
            "value": self.codepoint,
            "name": self.name,
            "category": self.category,
            "script": self.script,
            "occurrences": self.occurrences,
            "status": self.status,
            "fontIndex": self.font_index,
            "fontId": self.font_id,
            "fontLabel": self.font_label,
            "glyphName": self.glyph_name,
            "samples": [item.to_dict() for item in self.samples],
        }


@dataclass(frozen=True, slots=True)
class ScanPolicy:
    """Policy gates that turn findings into a CI exit status."""

    fail_on: FailPolicy = "missing-or-blank"
    max_fallback_percent: float | None = None


@dataclass(slots=True)
class ScanResult:
    """Complete deterministic result returned by the scanner."""

    root: Path
    sources: list[str]
    fonts: list[FontMetadata]
    routes: list[CharacterRoute]
    warnings: list[str]
    policy: ScanPolicy
    normalization: str
    include_keys: bool

    @property
    def routed(self) -> list[CharacterRoute]:
        return [route for route in self.routes if route.status != "ignored"]

    @property
    def total_occurrences(self) -> int:
        return sum(route.occurrences for route in self.routed)

    @property
    def fallback_occurrences(self) -> int:
        return sum(route.occurrences for route in self.routes if route.status == "fallback")

    @property
    def fallback_percent(self) -> float:
        if not self.total_occurrences:
            return 0.0
        return self.fallback_occurrences / self.total_occurrences * 100.0

    @property
    def missing(self) -> list[CharacterRoute]:
        return [route for route in self.routes if route.status == "missing"]

    @property
    def blank(self) -> list[CharacterRoute]:
        return [route for route in self.routes if route.status == "blank"]

    @property
    def passed(self) -> bool:
        if self.policy.fail_on == "missing" and self.missing:
            return False
        if self.policy.fail_on == "missing-or-blank" and (self.missing or self.blank):
            return False
        limit = self.policy.max_fallback_percent
        return limit is None or self.fallback_percent <= limit

    def summary(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "sourceFiles": len(self.sources),
            "fonts": len(self.fonts),
            "uniqueCharacters": len(self.routed),
            "occurrences": self.total_occurrences,
            "primaryUnique": sum(route.status == "primary" for route in self.routes),
            "fallbackUnique": sum(route.status == "fallback" for route in self.routes),
            "fallbackOccurrences": self.fallback_occurrences,
            "fallbackPercent": round(self.fallback_percent, 4),
            "missingUnique": len(self.missing),
            "missingOccurrences": sum(route.occurrences for route in self.missing),
            "blankUnique": len(self.blank),
            "blankOccurrences": sum(route.occurrences for route in self.blank),
            "ignoredUnique": sum(route.status == "ignored" for route in self.routes),
        }


def display_character(character: str) -> str:
    """Return an explicit token for invisible or whitespace characters."""

    replacements = {
        " ": "␠",
        "\t": "⇥",
        "\n": "↵",
        "\r": "␍",
        "\u00a0": "NBSP",
        "\u200b": "ZWSP",
        "\u200c": "ZWNJ",
        "\u200d": "ZWJ",
        "\ufeff": "BOM",
    }
    return replacements.get(character, character)
