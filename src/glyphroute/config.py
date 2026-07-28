"""Configuration loading and CLI override handling."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from glyphroute.model import FailPolicy, ScanPolicy
from glyphroute.unicode_data import parse_codepoint_token

DEFAULT_EXCLUDES = (
    "**/.git/**",
    "**/.venv/**",
    "**/node_modules/**",
    "**/dist/**",
    "**/build/**",
    "**/__pycache__/**",
)


class ConfigurationError(ValueError):
    """Raised for deterministic, user-actionable configuration errors."""


@dataclass(frozen=True, slots=True)
class FontSpec:
    path: Path
    label: str = ""
    face_index: int = 0


@dataclass(slots=True)
class ScanSettings:
    root: Path
    sources: list[str]
    fonts: list[FontSpec]
    exclude: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDES))
    normalization: str = "NFC"
    include_keys: bool = False
    ignore_codepoints: set[int] = field(default_factory=set)
    max_file_size: int = 5 * 1024 * 1024
    policy: ScanPolicy = field(default_factory=ScanPolicy)


def load_settings(
    config_path: Path | None,
    *,
    source_overrides: list[str] | None = None,
    font_overrides: list[str] | None = None,
    include_keys_override: bool | None = None,
    fail_on_override: FailPolicy | None = None,
    max_fallback_override: float | None = None,
) -> ScanSettings:
    """Load TOML config and apply explicit command-line values."""

    data: dict[str, Any] = {}
    if config_path is not None:
        resolved = config_path.resolve()
        if not resolved.is_file():
            raise ConfigurationError(f"configuration file does not exist: {config_path}")
        try:
            data = tomllib.loads(resolved.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ConfigurationError(f"cannot read configuration: {exc}") from exc
        root = resolved.parent
    else:
        root = Path.cwd().resolve()

    version = data.get("version", 1)
    if version != 1:
        raise ConfigurationError(f"unsupported configuration version: {version!r}")

    scan_data = _mapping(data.get("scan", {}), "[scan]")
    policy_data = _mapping(data.get("policy", {}), "[policy]")
    source_values = (
        source_overrides if source_overrides else _string_list(scan_data.get("sources", []))
    )
    font_specs = (
        [_parse_cli_font(value, root) for value in font_overrides]
        if font_overrides
        else _parse_config_fonts(data.get("fonts", []), root)
    )
    if not source_values:
        raise ConfigurationError("no sources configured; use --source or [scan].sources")
    if not font_specs:
        raise ConfigurationError("no fonts configured; use --font or [[fonts]]")

    normalization = str(scan_data.get("normalization", "NFC")).upper()
    if normalization not in {"NFC", "NFD", "NFKC", "NFKD", "NONE"}:
        raise ConfigurationError("normalization must be NFC, NFD, NFKC, NFKD, or none")

    include_keys = bool(scan_data.get("include_keys", False))
    if include_keys_override is not None:
        include_keys = include_keys_override

    ignore: set[int] = set()
    for token in _string_list(scan_data.get("ignore", [])):
        try:
            ignore.update(parse_codepoint_token(token))
        except ValueError as exc:
            raise ConfigurationError(str(exc)) from exc

    fail_on_raw = fail_on_override or str(policy_data.get("fail_on", "missing-or-blank"))
    if fail_on_raw not in {"missing", "missing-or-blank", "never"}:
        raise ConfigurationError("policy.fail_on must be missing, missing-or-blank, or never")
    fail_on: FailPolicy = fail_on_raw  # type: ignore[assignment]

    configured_fallback = policy_data.get("max_fallback_percent")
    max_fallback = (
        max_fallback_override if max_fallback_override is not None else configured_fallback
    )
    if max_fallback is not None:
        try:
            max_fallback = float(max_fallback)
        except (TypeError, ValueError) as exc:
            raise ConfigurationError("max_fallback_percent must be a number") from exc
        if not 0 <= max_fallback <= 100:
            raise ConfigurationError("max_fallback_percent must be between 0 and 100")

    max_file_size = scan_data.get("max_file_size", 5 * 1024 * 1024)
    if not isinstance(max_file_size, int) or max_file_size <= 0:
        raise ConfigurationError("scan.max_file_size must be a positive integer")

    excludes = list(DEFAULT_EXCLUDES)
    excludes.extend(_string_list(scan_data.get("exclude", [])))
    return ScanSettings(
        root=root,
        sources=source_values,
        fonts=font_specs,
        exclude=excludes,
        normalization=normalization,
        include_keys=include_keys,
        ignore_codepoints=ignore,
        max_file_size=max_file_size,
        policy=ScanPolicy(fail_on=fail_on, max_fallback_percent=max_fallback),
    )


def write_default_config(path: Path, force: bool = False) -> None:
    if path.exists() and not force:
        raise ConfigurationError(f"refusing to overwrite existing file: {path}")
    path.write_text(DEFAULT_CONFIG, encoding="utf-8")


def _parse_cli_font(value: str, root: Path) -> FontSpec:
    label = ""
    path_value = value
    if "=" in value:
        label, path_value = value.split("=", 1)
        label = label.strip()
    face_index = 0
    if "#" in path_value:
        candidate, suffix = path_value.rsplit("#", 1)
        if suffix.isdigit():
            path_value = candidate
            face_index = int(suffix)
    return FontSpec(path=_resolve(root, path_value), label=label, face_index=face_index)


def _parse_config_fonts(value: Any, root: Path) -> list[FontSpec]:
    if not isinstance(value, list):
        raise ConfigurationError("[[fonts]] must be an array of tables")
    result: list[FontSpec] = []
    for index, item in enumerate(value):
        if isinstance(item, str):
            result.append(_parse_cli_font(item, root))
            continue
        mapping = _mapping(item, f"fonts[{index}]")
        path_value = mapping.get("path")
        if not isinstance(path_value, str) or not path_value.strip():
            raise ConfigurationError(f"fonts[{index}].path must be a non-empty string")
        face = mapping.get("face", 0)
        if not isinstance(face, int) or face < 0:
            raise ConfigurationError(f"fonts[{index}].face must be a non-negative integer")
        label = mapping.get("label", "")
        if not isinstance(label, str):
            raise ConfigurationError(f"fonts[{index}].label must be a string")
        result.append(FontSpec(_resolve(root, path_value), label.strip(), face))
    return result


def _resolve(root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return (root / path).resolve() if not path.is_absolute() else path.resolve()


def _mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigurationError(f"{label} must be a table")
    return value


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigurationError("expected an array of strings")
    return [item for item in value if item.strip()]


DEFAULT_CONFIG = """\
version = 1

[scan]
sources = ["locales/**/*.json", "content/**/*.md"]
exclude = ["**/fixtures/**"]
normalization = "NFC"
include_keys = false
ignore = []
max_file_size = 5242880

[policy]
fail_on = "missing-or-blank"
max_fallback_percent = 35

[[fonts]]
path = "fonts/Primary.ttf"
label = "Primary"

[[fonts]]
path = "fonts/Fallback-CJK.otf"
label = "CJK fallback"
"""
