"""Source expansion and format-aware extraction."""

from __future__ import annotations

import ast
import csv
import fnmatch
import glob
import json
import re
import tomllib
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from glyphroute.model import CorpusCharacter, Occurrence

SUPPORTED_EXTENSIONS = {
    ".arb",
    ".csv",
    ".json",
    ".md",
    ".markdown",
    ".po",
    ".pot",
    ".properties",
    ".strings",
    ".toml",
    ".tsv",
    ".txt",
    ".yaml",
    ".yml",
}


class CorpusError(ValueError):
    """Raised when the requested source corpus cannot be read safely."""


@dataclass(frozen=True, slots=True)
class Segment:
    text: str
    location: str


@dataclass(slots=True)
class Corpus:
    characters: dict[int, CorpusCharacter]
    files: list[str]
    warnings: list[str]


def collect_corpus(
    root: Path,
    patterns: list[str],
    excludes: list[str],
    *,
    normalization: str,
    include_keys: bool,
    max_file_size: int,
) -> Corpus:
    """Expand sources, extract user-facing strings, and aggregate scalars."""

    paths = expand_sources(root, patterns, excludes)
    if not paths:
        raise CorpusError("source patterns matched no supported text files")

    characters: dict[int, CorpusCharacter] = {}
    warnings: list[str] = []
    files: list[str] = []
    for path in paths:
        size = path.stat().st_size
        relative = _relative(path, root)
        if size > max_file_size:
            warnings.append(
                f"skipped {relative}: {size} bytes exceeds max_file_size={max_file_size}"
            )
            continue
        try:
            raw = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise CorpusError(f"{relative} is not valid UTF-8 at byte {exc.start}") from exc
        except OSError as exc:
            raise CorpusError(f"cannot read {relative}: {exc}") from exc

        try:
            segments = extract_segments(path, raw, include_keys)
        except (ValueError, json.JSONDecodeError, tomllib.TOMLDecodeError) as exc:
            raise CorpusError(f"cannot parse {relative}: {exc}") from exc
        files.append(relative)
        _aggregate(
            characters,
            raw,
            relative,
            segments,
            normalization=normalization,
        )

    if not files:
        raise CorpusError("all matched source files were skipped")
    if not characters:
        warnings.append("the selected sources contain no extractable characters")
    return Corpus(characters=characters, files=files, warnings=warnings)


def expand_sources(root: Path, patterns: list[str], excludes: list[str]) -> list[Path]:
    """Expand files, directories, and recursive globs deterministically."""

    candidates: set[Path] = set()
    for pattern in patterns:
        expanded = Path(pattern).expanduser()
        raw = str(expanded if expanded.is_absolute() else root / expanded)
        # pathlib does not support absolute glob patterns, but CLI sources do.
        matches = [Path(item) for item in glob.glob(raw, recursive=True)]  # noqa: PTH207
        if not matches and not glob.has_magic(raw):
            matches = [Path(raw)]
        for match in matches:
            if match.is_dir():
                candidates.update(
                    path for path in match.rglob("*") if path.is_file() and _supported(path)
                )
            elif match.is_file() and _supported(match):
                candidates.add(match.resolve())

    kept: list[Path] = []
    for path in candidates:
        relative = _relative(path, root)
        normalized = relative.replace("\\", "/")
        if any(fnmatch.fnmatch(normalized, pattern) for pattern in excludes):
            continue
        kept.append(path)
    return sorted(kept, key=lambda item: _relative(item, root).casefold())


def extract_segments(path: Path, raw: str, include_keys: bool) -> list[Segment]:
    suffix = path.suffix.lower()
    if suffix in {".json", ".arb"}:
        return _extract_structured(json.loads(raw), include_keys)
    if suffix == ".toml":
        return _extract_structured(tomllib.loads(raw), include_keys)
    if suffix in {".csv", ".tsv"}:
        return _extract_delimited(raw, "\t" if suffix == ".tsv" else ",")
    if suffix in {".po", ".pot"}:
        return _extract_po(raw, include_keys)
    if suffix == ".properties":
        return _extract_properties(raw, include_keys)
    if suffix == ".strings":
        return _extract_apple_strings(raw, include_keys)
    if suffix in {".yaml", ".yml"}:
        return _extract_yaml(raw, include_keys)
    if suffix in {".md", ".markdown"}:
        return [Segment(_strip_markdown(raw), "$")]
    return [Segment(raw, "$")]


def _extract_structured(value: Any, include_keys: bool, location: str = "$") -> list[Segment]:
    result: list[Segment] = []
    if isinstance(value, str):
        result.append(Segment(value, location))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            result.extend(_extract_structured(item, include_keys, f"{location}[{index}]"))
    elif isinstance(value, dict):
        for key, item in value.items():
            child = f"{location}.{key}"
            if include_keys:
                result.append(Segment(str(key), f"{child}<key>"))
            result.extend(_extract_structured(item, include_keys, child))
    return result


def _extract_delimited(raw: str, delimiter: str) -> list[Segment]:
    rows = csv.reader(raw.splitlines(), delimiter=delimiter)
    return [
        Segment(cell, f"$[{row_index}][{column_index}]")
        for row_index, row in enumerate(rows)
        for column_index, cell in enumerate(row)
        if cell
    ]


def _extract_po(raw: str, include_keys: bool) -> list[Segment]:
    result: list[Segment] = []
    active_kind = ""
    chunks: list[str] = []
    entry = 0

    def flush() -> None:
        nonlocal chunks, active_kind
        if chunks and (active_kind != "msgid" or include_keys):
            result.append(Segment("".join(chunks), f"$[{entry}].{active_kind}"))
        chunks = []
        active_kind = ""

    for line in [*raw.splitlines(), ""]:
        stripped = line.strip()
        match = re.match(r'^(msgid|msgstr)(?:\[\d+\])?\s+(".*")$', stripped)
        if match:
            flush()
            active_kind = match.group(1)
            chunks.append(_quoted(match.group(2)))
        elif active_kind and stripped.startswith('"'):
            chunks.append(_quoted(stripped))
        elif not stripped:
            flush()
            entry += 1
    return result


def _extract_properties(raw: str, include_keys: bool) -> list[Segment]:
    result: list[Segment] = []
    for line_number, line in enumerate(raw.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "!")):
            continue
        match = re.match(r"([^:=\s]+)\s*[:=\s]\s*(.*)$", stripped)
        if not match:
            continue
        key, value = match.groups()
        if include_keys:
            result.append(Segment(key, f"$line[{line_number}].key"))
        result.append(Segment(value, f"$line[{line_number}].value"))
    return result


def _extract_apple_strings(raw: str, include_keys: bool) -> list[Segment]:
    result: list[Segment] = []
    pattern = re.compile(r'"((?:\\.|[^"\\])*)"\s*=\s*"((?:\\.|[^"\\])*)"\s*;')
    for index, match in enumerate(pattern.finditer(raw)):
        if include_keys:
            result.append(Segment(_unescape(match.group(1)), f"$[{index}].key"))
        result.append(Segment(_unescape(match.group(2)), f"$[{index}].value"))
    return result


def _extract_yaml(raw: str, include_keys: bool) -> list[Segment]:
    """Conservative scalar extraction without requiring a YAML runtime."""

    result: list[Segment] = []
    for line_number, line in enumerate(raw.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "---", "...")):
            continue
        match = re.match(r"(?:-\s*)?([^:#][^:]*?):\s*(.*?)\s*(?:#.*)?$", stripped)
        if match:
            key, value = match.groups()
            if include_keys:
                result.append(Segment(_strip_quotes(key.strip()), f"$line[{line_number}].key"))
            if value and value not in {"|", ">"}:
                result.append(Segment(_strip_quotes(value.strip()), f"$line[{line_number}].value"))
            continue
        if stripped.startswith("- "):
            result.append(Segment(_strip_quotes(stripped[2:].strip()), f"$line[{line_number}]"))
    return result


def _strip_markdown(raw: str) -> str:
    value = re.sub(r"```.*?```", "", raw, flags=re.DOTALL)
    value = re.sub(r"`[^`]*`", "", value)
    value = re.sub(r"!\[([^]]*)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"<[^>]+>", "", value)
    value = re.sub(r"(?m)^\s{0,3}(?:#{1,6}|[-*+] |\d+\. |> ?)", "", value)
    value = re.sub(r"[*_~]", "", value)
    return value


def _aggregate(
    target: dict[int, CorpusCharacter],
    raw: str,
    relative: str,
    segments: Iterable[Segment],
    *,
    normalization: str,
) -> None:
    search_start = 0
    for segment in segments:
        normal_form = cast(Literal["NFC", "NFD", "NFKC", "NFKD"], normalization)
        text = (
            unicodedata.normalize(normal_form, segment.text)
            if normalization != "NONE"
            else segment.text
        )
        located = raw.find(segment.text, search_start) if segment.text else -1
        if located >= 0:
            search_start = located + len(segment.text)
            base_line = raw.count("\n", 0, located) + 1
            last_newline = raw.rfind("\n", 0, located)
            base_column = located - last_newline
        else:
            base_line = 1
            base_column = 1

        line = base_line
        column = base_column
        for character in text:
            value = ord(character)
            entry = target.setdefault(value, CorpusCharacter(character))
            entry.add(Occurrence(relative, line, column, segment.location))
            if character == "\n":
                line += 1
                column = 1
            else:
                column += 1


def _supported(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def _relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _quoted(value: str) -> str:
    parsed = ast.literal_eval(value)
    if not isinstance(parsed, str):
        raise ValueError("expected quoted string")
    return parsed


def _unescape(value: str) -> str:
    try:
        return _quoted(f'"{value}"')
    except (SyntaxError, ValueError):
        return value


def _strip_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        try:
            return _quoted(value) if value[0] == '"' else value[1:-1]
        except (SyntaxError, ValueError):
            return value[1:-1]
    return value
