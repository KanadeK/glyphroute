#!/usr/bin/env python3
"""Run the complete local release gate with one cross-platform command."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def tool(name: str) -> str:
    suffix = ".exe" if os.name == "nt" else ""
    candidate = Path(PYTHON).with_name(f"{name}{suffix}")
    return str(candidate) if candidate.is_file() else name


def run(command: list[str], *, expected: int = 0) -> None:
    printable = " ".join(command)
    print(f"\n→ {printable}", flush=True)
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(ROOT / "src")
    completed = subprocess.run(command, cwd=ROOT, env=environment, check=False)
    if completed.returncode != expected:
        raise SystemExit(
            f"Command returned {completed.returncode}; expected {expected}: {printable}"
        )


def validate_repository_metadata() -> None:
    yaml_files = [
        *sorted((ROOT / ".github" / "workflows").glob("*.yml")),
        ROOT / "action.yml",
        *sorted((ROOT / ".github" / "ISSUE_TEMPLATE").glob("*.yml")),
    ]
    for path in yaml_files:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise SystemExit(f"Expected a YAML mapping in {path.relative_to(ROOT)}")
    json.loads((ROOT / "docs" / "demo" / "report.json").read_text(encoding="utf-8"))
    print(f"\nValidated {len(yaml_files)} YAML files and the demo JSON report.", flush=True)


def main() -> int:
    run([PYTHON, "scripts/generate_demo_assets.py"])
    run([tool("ruff"), "format", "--check", "."])
    run([tool("ruff"), "check", "."])
    run([tool("mypy"), "src/glyphroute"])
    run([tool("coverage"), "erase"])
    run([tool("coverage"), "run", "-m", "unittest", "discover", "-s", "tests", "-v"])
    run([tool("coverage"), "report"])
    run(
        [
            PYTHON,
            "-m",
            "glyphroute",
            "scan",
            "--config",
            "examples/glyphroute.toml",
            "--quiet",
        ]
    )
    run(
        [
            PYTHON,
            "-m",
            "glyphroute",
            "scan",
            "--config",
            "examples/glyphroute-risk.toml",
            "--quiet",
        ],
        expected=1,
    )
    with tempfile.TemporaryDirectory(prefix="glyphroute-check-") as directory:
        temporary = Path(directory)
        run(
            [
                PYTHON,
                "-m",
                "glyphroute",
                "scan",
                "--config",
                "examples/glyphroute-risk.toml",
                "--fail-on",
                "never",
                "--json",
                str(temporary / "report.json"),
                "--html",
                str(temporary / "report.html"),
                "--sarif",
                str(temporary / "report.sarif"),
                "--quiet",
            ]
        )
        run(
            [
                PYTHON,
                "-m",
                "glyphroute",
                "subset",
                "--config",
                "examples/glyphroute.toml",
                "--flavor",
                "woff2",
                "--output-dir",
                str(temporary / "fonts"),
                "--css",
                str(temporary / "fonts.css"),
            ]
        )
    run([PYTHON, "scripts/build_demo.py"])
    validate_repository_metadata()
    run([PYTHON, "-m", "build"])
    distributions = sorted(str(path) for path in (ROOT / "dist").glob("*"))
    if not distributions:
        raise SystemExit("Build produced no files in dist/")
    run([tool("twine"), "check", *distributions])
    print("\nAll GlyphRoute release gates passed.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
