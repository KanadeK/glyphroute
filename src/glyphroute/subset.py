"""Generate one deterministic subset per selected font route."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Literal

from fontTools import subset
from fontTools.ttLib import TTFont, TTLibError

from glyphroute.model import ScanResult

Flavor = Literal["ttf", "woff", "woff2"]


class SubsetError(ValueError):
    """Raised for an actionable subsetting failure."""


def build_subsets(
    result: ScanResult,
    output_dir: Path,
    *,
    flavor: Flavor,
    css_path: Path | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    artifacts: list[dict[str, Any]] = []
    css_rules: list[str] = []
    for index, metadata in enumerate(result.fonts):
        codepoints = {
            route.codepoint
            for route in result.routes
            if route.font_index == index and route.status in {"primary", "fallback", "blank"}
        }
        if not codepoints:
            continue
        extension = "ttf" if flavor == "ttf" else flavor
        filename = f"{index + 1:02d}-{_slug(metadata.label)}.subset.{extension}"
        destination = output_dir / filename
        try:
            font = TTFont(metadata.path, fontNumber=metadata.face_index)
            options = subset.Options()
            options.flavor = None if flavor == "ttf" else flavor
            options.layout_features = ["*"]
            options.name_IDs = ["*"]
            options.name_legacy = True
            options.name_languages = ["*"]
            worker = subset.Subsetter(options=options)
            worker.populate(unicodes=codepoints)
            worker.subset(font)
            font.save(destination)
            font.close()
        except (OSError, TTLibError, ImportError) as exc:
            raise SubsetError(f"cannot build {flavor} subset for {metadata.label}: {exc}") from exc

        artifact = {
            "fontId": metadata.id,
            "label": metadata.label,
            "file": filename,
            "format": flavor,
            "characters": len(codepoints),
            "unicodeRange": _unicode_range(codepoints),
            "bytes": destination.stat().st_size,
            "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        }
        artifacts.append(artifact)
        css_rules.append(_css_rule(metadata.label, filename, flavor, codepoints))

    manifest = {
        "schemaVersion": "1.0",
        "tool": "GlyphRoute",
        "licenseNotice": (
            "Subsetting does not change the source font license. "
            "Verify that each font license permits modification and redistribution."
        ),
        "artifacts": artifacts,
    }
    manifest_path = output_dir / "glyphroute-subsets.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if css_path is not None:
        css_path.parent.mkdir(parents=True, exist_ok=True)
        css_path.write_text("\n\n".join(css_rules) + "\n", encoding="utf-8")
    return manifest


def _css_rule(label: str, filename: str, flavor: str, codepoints: set[int]) -> str:
    format_name = {"ttf": "truetype", "woff": "woff", "woff2": "woff2"}[flavor]
    family = label.replace("\\", "\\\\").replace("'", "\\'")
    return (
        "@font-face {\n"
        f"  font-family: '{family}';\n"
        f"  src: url('./{filename}') format('{format_name}');\n"
        "  font-display: swap;\n"
        f"  unicode-range: {_unicode_range(codepoints)};\n"
        "}"
    )


def _unicode_range(codepoints: set[int]) -> str:
    if not codepoints:
        return ""
    sorted_values = sorted(codepoints)
    ranges: list[tuple[int, int]] = []
    start = previous = sorted_values[0]
    for value in sorted_values[1:]:
        if value == previous + 1:
            previous = value
            continue
        ranges.append((start, previous))
        start = previous = value
    ranges.append((start, previous))
    return ", ".join(
        f"U+{start:X}" if start == end else f"U+{start:X}-{end:X}" for start, end in ranges
    )


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug or "font"
