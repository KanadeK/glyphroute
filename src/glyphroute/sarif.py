"""SARIF 2.1.0 output for GitHub code scanning."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from glyphroute import __version__
from glyphroute.model import CharacterRoute, ScanResult, display_character


def sarif_dict(result: ScanResult) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    for route in result.routes:
        if route.status not in {"missing", "blank"}:
            continue
        findings.append(_route_result(route))

    limit = result.policy.max_fallback_percent
    if limit is not None and result.fallback_percent > limit:
        location = (
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": result.sources[0]},
                    "region": {"startLine": 1, "startColumn": 1},
                }
            }
            if result.sources
            else None
        )
        item: dict[str, Any] = {
            "ruleId": "GR003",
            "level": "warning",
            "message": {
                "text": (
                    f"Fallback usage is {result.fallback_percent:.2f}%, "
                    f"above the configured {limit:.2f}% budget."
                )
            },
        }
        if location:
            item["locations"] = [location]
        findings.append(item)

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "GlyphRoute",
                        "version": __version__,
                        "informationUri": "https://github.com/KanadeK/glyphroute",
                        "rules": [
                            _rule(
                                "GR001",
                                "Missing glyph",
                                "No configured font maps a character used by the source corpus.",
                            ),
                            _rule(
                                "GR002",
                                "Blank glyph",
                                "A font maps the character, but its glyph has no drawable outline.",
                            ),
                            _rule(
                                "GR003",
                                "Fallback budget exceeded",
                                "Fallback usage is above the configured occurrence budget.",
                            ),
                        ],
                    }
                },
                "results": findings,
            }
        ],
    }


def write_sarif(result: ScanResult, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(sarif_dict(result), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _route_result(route: CharacterRoute) -> dict[str, Any]:
    is_missing = route.status == "missing"
    rule = "GR001" if is_missing else "GR002"
    message = f"{display_character(route.character)} U+{route.codepoint:04X} ({route.name}) " + (
        "is not mapped by any configured font."
        if is_missing
        else f"maps to a blank outline in {route.font_label}."
    )
    locations = [
        {
            "physicalLocation": {
                "artifactLocation": {"uri": sample.path},
                "region": {
                    "startLine": max(1, sample.line),
                    "startColumn": max(1, sample.column),
                    "endColumn": max(2, sample.column + 1),
                },
            },
            "logicalLocations": (
                [{"fullyQualifiedName": sample.location}] if sample.location else []
            ),
        }
        for sample in route.samples
    ]
    return {
        "ruleId": rule,
        "level": "error",
        "message": {"text": message},
        "locations": locations,
        "properties": {
            "codepoint": f"U+{route.codepoint:04X}",
            "script": route.script,
            "occurrences": route.occurrences,
        },
    }


def _rule(identifier: str, name: str, description: str) -> dict[str, Any]:
    return {
        "id": identifier,
        "name": name.replace(" ", ""),
        "shortDescription": {"text": name},
        "fullDescription": {"text": description},
        "helpUri": f"https://kanadek.github.io/glyphroute/#rule-{identifier.lower()}",
        "defaultConfiguration": {"level": "error" if identifier != "GR003" else "warning"},
    }
