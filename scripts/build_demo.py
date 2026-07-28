#!/usr/bin/env python3
"""Build the self-contained Pages demo from the intentionally risky fixture."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from glyphroute.config import load_settings
from glyphroute.report import write_html, write_json
from glyphroute.routes import scan

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    settings = load_settings(
        ROOT / "examples" / "glyphroute-risk.toml",
    )
    result = scan(settings)
    output = ROOT / "docs" / "demo"
    generated_at = datetime(2026, 7, 28, tzinfo=UTC)
    write_html(result, output / "index.html", generated_at=generated_at)
    write_json(result, output / "report.json", generated_at=generated_at)
    print(f"Built demo report in {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
