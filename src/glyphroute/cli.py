"""Command-line interface for GlyphRoute."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from glyphroute import __version__
from glyphroute.config import (
    ConfigurationError,
    FontSpec,
    ScanSettings,
    load_settings,
    write_default_config,
)
from glyphroute.corpus import CorpusError
from glyphroute.fonts import FontError, load_font
from glyphroute.model import FailPolicy
from glyphroute.report import terminal_report, write_html, write_json
from glyphroute.routes import scan
from glyphroute.sarif import write_sarif
from glyphroute.subset import Flavor, SubsetError, build_subsets


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    if not getattr(arguments, "command", None):
        parser.print_help()
        return 2
    try:
        if arguments.command == "scan":
            return _run_scan(arguments)
        if arguments.command == "subset":
            return _run_subset(arguments)
        if arguments.command == "inspect":
            return _run_inspect(arguments)
        if arguments.command == "init":
            write_default_config(arguments.output, arguments.force)
            print(f"Created {arguments.output}")
            return 0
    except (ConfigurationError, CorpusError, FontError, SubsetError, OSError) as exc:
        print(f"glyphroute: error: {exc}", file=sys.stderr)
        return 2
    parser.error(f"unknown command: {arguments.command}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="glyphroute",
        description="Trace real copy through an ordered font fallback chain.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    scan_parser = subparsers.add_parser("scan", help="scan copy and enforce coverage policy")
    _add_scan_arguments(scan_parser)
    scan_parser.add_argument("--json", type=Path, help="write a machine-readable JSON report")
    scan_parser.add_argument("--html", type=Path, help="write a self-contained HTML report")
    scan_parser.add_argument("--sarif", type=Path, help="write SARIF 2.1.0 for code scanning")
    scan_parser.add_argument("--quiet", action="store_true", help="suppress the terminal report")
    scan_parser.add_argument("--no-color", action="store_true", help="disable ANSI colors")

    subset_parser = subparsers.add_parser(
        "subset", help="build one subset for each selected font route"
    )
    _add_scan_arguments(subset_parser)
    subset_parser.add_argument(
        "--output-dir", type=Path, default=Path("dist/fonts"), help="subset output directory"
    )
    subset_parser.add_argument("--flavor", choices=["ttf", "woff", "woff2"], default="ttf")
    subset_parser.add_argument("--css", type=Path, help="write matching @font-face CSS")
    subset_parser.add_argument(
        "--allow-findings",
        action="store_true",
        help="build covered subsets even when the scan policy fails",
    )

    inspect_parser = subparsers.add_parser("inspect", help="show font metadata and coverage")
    inspect_parser.add_argument("fonts", nargs="+", help="font path, optionally PATH#FACE")
    inspect_parser.add_argument("--json", type=Path, help="write JSON instead of terminal text")

    init_parser = subparsers.add_parser("init", help="create a documented starter config")
    init_parser.add_argument(
        "--output", type=Path, default=Path("glyphroute.toml"), help="config path"
    )
    init_parser.add_argument("--force", action="store_true", help="overwrite an existing config")
    return parser


def _add_scan_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", type=Path, help="TOML config; auto-detects glyphroute.toml")
    parser.add_argument(
        "-s",
        "--source",
        action="append",
        help="file, directory, or recursive glob; repeat for multiple sources",
    )
    parser.add_argument(
        "-f",
        "--font",
        action="append",
        help="ordered font as PATH, PATH#FACE, or LABEL=PATH; repeat in fallback order",
    )
    parser.add_argument(
        "--include-keys",
        action="store_const",
        const=True,
        default=None,
        help="scan structured localization keys as visible text",
    )
    parser.add_argument(
        "--fail-on",
        choices=["missing", "missing-or-blank", "never"],
        help="override the configured policy",
    )
    parser.add_argument(
        "--max-fallback-percent",
        type=float,
        help="fail when fallback occurrences exceed this percentage",
    )


def _run_scan(arguments: argparse.Namespace) -> int:
    result = scan(_settings(arguments))
    if arguments.json:
        write_json(result, arguments.json)
    if arguments.html:
        write_html(result, arguments.html)
    if arguments.sarif:
        write_sarif(result, arguments.sarif)
    if not arguments.quiet:
        color = not arguments.no_color and sys.stdout.isatty() and "NO_COLOR" not in os.environ
        print(terminal_report(result, color=color))
    return 0 if result.passed else 1


def _run_subset(arguments: argparse.Namespace) -> int:
    result = scan(_settings(arguments))
    if not result.passed and not arguments.allow_findings:
        print(terminal_report(result), file=sys.stderr)
        raise SubsetError(
            "scan policy failed; fix findings or repeat with --allow-findings for a partial subset"
        )
    flavor: Flavor = arguments.flavor
    manifest = build_subsets(
        result,
        arguments.output_dir,
        flavor=flavor,
        css_path=arguments.css,
    )
    total_before = sum(
        font.file_size
        for index, font in enumerate(result.fonts)
        if any(route.font_index == index for route in result.routes)
    )
    total_after = sum(item["bytes"] for item in manifest["artifacts"])
    reduction = 0.0 if not total_before else (1 - total_after / total_before) * 100
    print(
        f"Built {len(manifest['artifacts'])} subsets in {arguments.output_dir} "
        f"({total_after} bytes, {reduction:.1f}% smaller than selected source fonts)"
    )
    return 0 if result.passed else 1


def _run_inspect(arguments: argparse.Namespace) -> int:
    fonts = [
        load_font(_standalone_font_spec(value), index)
        for index, value in enumerate(arguments.fonts)
    ]
    data = [font.public_dict() for font in fonts]
    if arguments.json:
        arguments.json.parent.mkdir(parents=True, exist_ok=True)
        arguments.json.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    else:
        for font in data:
            print(
                f"{font['label']}\n"
                f"  {font['path']}#{font['faceIndex']}\n"
                f"  {font['codepointCount']} codepoints · {font['glyphCount']} glyphs · "
                f"{font['fileSize']} bytes\n"
                f"  version: {font['version'] or 'unknown'}\n"
                f"  license: {font['license'] or font['licenseUrl'] or 'not declared in name table'}"
            )
    return 0


def _settings(arguments: argparse.Namespace) -> ScanSettings:
    config = arguments.config
    if config is None and Path("glyphroute.toml").is_file():
        config = Path("glyphroute.toml")
    fail_on: FailPolicy | None = arguments.fail_on
    return load_settings(
        config,
        source_overrides=arguments.source,
        font_overrides=arguments.font,
        include_keys_override=arguments.include_keys,
        fail_on_override=fail_on,
        max_fallback_override=arguments.max_fallback_percent,
    )


def _standalone_font_spec(value: str) -> FontSpec:
    face = 0
    path_value = value
    if "#" in value:
        candidate, suffix = value.rsplit("#", 1)
        if suffix.isdigit():
            path_value = candidate
            face = int(suffix)
    return FontSpec(Path(path_value).expanduser().resolve(), face_index=face)
