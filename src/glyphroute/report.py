"""Terminal, JSON, and self-contained HTML report generation."""

from __future__ import annotations

import html
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from glyphroute import __version__
from glyphroute.model import CharacterRoute, ScanResult, display_character

SCHEMA_VERSION = "1.0"


def result_to_dict(result: ScanResult, *, generated_at: datetime | None = None) -> dict[str, Any]:
    assigned_unique = Counter(
        route.font_index for route in result.routes if route.font_index is not None
    )
    assigned_occurrences = Counter(
        {
            index: sum(route.occurrences for route in result.routes if route.font_index == index)
            for index in range(len(result.fonts))
        }
    )
    fonts: list[dict[str, Any]] = []
    for index, font in enumerate(result.fonts):
        data = font.public_dict(assigned_unique[index], assigned_occurrences[index])
        data["path"] = _relative(Path(font.path), result.root)
        fonts.append(data)

    script_counts: Counter[str] = Counter()
    for route in result.routed:
        script_counts[route.script] += route.occurrences
    return {
        "schemaVersion": SCHEMA_VERSION,
        "tool": {"name": "GlyphRoute", "version": __version__},
        "generatedAt": (generated_at or datetime.now(UTC)).isoformat(),
        "summary": result.summary(),
        "policy": {
            "failOn": result.policy.fail_on,
            "maxFallbackPercent": result.policy.max_fallback_percent,
        },
        "scan": {
            "normalization": result.normalization,
            "includeKeys": result.include_keys,
            "sources": result.sources,
        },
        "fonts": fonts,
        "scripts": [
            {"name": name, "occurrences": count}
            for name, count in sorted(script_counts.items(), key=lambda item: (-item[1], item[0]))
        ],
        "characters": [route.to_dict() for route in result.routes],
        "warnings": result.warnings,
        "privacy": {
            "sourceTextIncluded": False,
            "absoluteRootIncluded": False,
            "fontBytesIncluded": False,
        },
    }


def write_json(result: ScanResult, output: Path, *, generated_at: datetime | None = None) -> None:
    _ensure_parent(output)
    output.write_text(
        json.dumps(result_to_dict(result, generated_at=generated_at), ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )


def terminal_report(result: ScanResult, *, color: bool = False) -> str:
    summary = result.summary()
    status = _paint("PASS", "32", color) if result.passed else _paint("FAIL", "31", color)
    lines = [
        f"GlyphRoute {status}",
        (
            f"{summary['sourceFiles']} files · {summary['fonts']} fonts · "
            f"{summary['uniqueCharacters']} unique characters · {summary['occurrences']} occurrences"
        ),
        (
            f"primary {summary['primaryUnique']} · fallback {summary['fallbackUnique']} "
            f"({summary['fallbackPercent']:.2f}%) · missing {summary['missingUnique']} · "
            f"blank {summary['blankUnique']}"
        ),
        "",
        "Font route",
    ]
    for index, font in enumerate(result.fonts):
        unique = sum(route.font_index == index for route in result.routes)
        occurrences = sum(route.occurrences for route in result.routes if route.font_index == index)
        lines.append(f"  {index + 1}. {font.label} — {unique} unique / {occurrences} occurrences")

    issues = [route for route in result.routes if route.status in {"missing", "blank"}]
    if issues:
        lines.extend(["", "Blocking findings"])
        for route in issues[:20]:
            sample = route.samples[0] if route.samples else None
            position = (
                f"{sample.path}:{sample.line}:{sample.column}" if sample is not None else "unknown"
            )
            lines.append(
                f"  {route.status.upper():7} {display_character(route.character)} "
                f"U+{route.codepoint:04X} {route.name} — {position}"
            )
        if len(issues) > 20:
            lines.append(f"  … {len(issues) - 20} more; write JSON or HTML for the full list")

    if result.warnings:
        lines.extend(["", "Warnings"])
        lines.extend(f"  - {warning}" for warning in result.warnings)
    return "\n".join(lines)


def write_html(result: ScanResult, output: Path, *, generated_at: datetime | None = None) -> None:
    data = result_to_dict(result, generated_at=generated_at)
    summary = data["summary"]
    routes = result.routes
    issue_rows = "\n".join(_issue_row(route) for route in routes if route.status != "ignored")
    font_rows = "\n".join(
        (
            f"<tr><td>{index + 1}</td><td>{html.escape(font['label'])}</td>"
            f"<td>{html.escape(font['family'])}</td><td>{font['assignedUnique']}</td>"
            f"<td>{font['assignedOccurrences']}</td><td>{font['codepointCount']}</td></tr>"
        )
        for index, font in enumerate(data["fonts"])
    )
    warnings = (
        "".join(f"<li>{html.escape(item)}</li>" for item in result.warnings)
        or "<li>No warnings.</li>"
    )
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    status_class = "pass" if result.passed else "fail"
    status_text = "PASS" if result.passed else "FAIL"
    body = _HTML_TEMPLATE.format(
        version=html.escape(__version__),
        status_class=status_class,
        status_text=status_text,
        files=summary["sourceFiles"],
        fonts=summary["fonts"],
        unique=summary["uniqueCharacters"],
        occurrences=summary["occurrences"],
        fallback=summary["fallbackPercent"],
        missing=summary["missingUnique"],
        blank=summary["blankUnique"],
        issue_rows=issue_rows,
        font_rows=font_rows,
        warnings=warnings,
        payload=payload,
    )
    _ensure_parent(output)
    output.write_text(body, encoding="utf-8")


def _issue_row(route: CharacterRoute) -> str:
    sample = route.samples[0] if route.samples else None
    source = f"{sample.path}:{sample.line}:{sample.column}" if sample is not None else "unknown"
    font = route.font_label or "—"
    return (
        f'<tr data-status="{route.status}" data-search="'
        f'{html.escape((route.name + " " + source + " " + font).lower(), quote=True)}">'
        f'<td><span class="badge {route.status}">{route.status}</span></td>'
        f'<td class="glyph">{html.escape(display_character(route.character))}</td>'
        f"<td><code>U+{route.codepoint:04X}</code></td>"
        f"<td>{html.escape(route.name)}</td><td>{html.escape(route.script)}</td>"
        f"<td>{route.occurrences}</td><td>{html.escape(font)}</td>"
        f"<td><code>{html.escape(source)}</code></td></tr>"
    )


def _relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def _paint(value: str, code: str, enabled: bool) -> str:
    return f"\033[{code}m{value}\033[0m" if enabled else value


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


_HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>GlyphRoute report</title>
<style>
:root{{--ink:#172033;--muted:#667085;--paper:#f7f8fc;--card:#fff;--line:#dce2ec;--violet:#6d4aff;--green:#16794b;--red:#c4323f;--amber:#9a6700}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 Inter,ui-sans-serif,system-ui,sans-serif}}
main{{max-width:1180px;margin:auto;padding:48px 24px 80px}}header{{display:flex;justify-content:space-between;gap:24px;align-items:flex-start;margin-bottom:28px}}
h1{{font-size:34px;margin:0 0 6px;letter-spacing:-.04em}}h2{{font-size:19px;margin:0 0 14px}}p{{margin:0;color:var(--muted)}}
.status{{font-weight:800;padding:8px 14px;border-radius:999px}}.status.pass{{background:#dff7e9;color:var(--green)}}.status.fail{{background:#ffe3e5;color:var(--red)}}
.grid{{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin:22px 0}}.metric,.panel{{background:var(--card);border:1px solid var(--line);border-radius:14px;box-shadow:0 5px 18px #1720330a}}
.metric{{padding:17px}}.metric strong{{display:block;font-size:24px;letter-spacing:-.03em}}.metric span{{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.05em}}
.panel{{padding:20px;margin-top:16px;overflow:hidden}}.toolbar{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}}
input,select{{border:1px solid var(--line);background:var(--card);color:var(--ink);padding:9px 11px;border-radius:9px;font:inherit}}input{{min-width:260px;flex:1}}
.table-wrap{{overflow:auto;max-height:650px}}table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{padding:10px 9px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}}th{{position:sticky;top:0;background:var(--card);z-index:1;color:var(--muted)}}.glyph{{font-size:22px}}
.badge{{font-size:11px;font-weight:750;border-radius:99px;padding:4px 8px}}.primary{{background:#e9e4ff;color:#5236cb}}.fallback{{background:#fff0c2;color:var(--amber)}}.missing,.blank{{background:#ffe3e5;color:var(--red)}}code{{font:12px ui-monospace,SFMono-Regular,Consolas,monospace}}ul{{margin:0;padding-left:20px;color:var(--muted)}}
footer{{margin-top:22px;color:var(--muted);font-size:12px}}
@media(max-width:850px){{.grid{{grid-template-columns:repeat(3,1fr)}}header{{display:block}}.status{{display:inline-block;margin-top:14px}}}}
@media(max-width:520px){{.grid{{grid-template-columns:repeat(2,1fr)}}main{{padding:28px 14px 60px}}}}
@media(prefers-color-scheme:dark){{:root{{--ink:#edf1f7;--muted:#a7b0c0;--paper:#0c1018;--card:#141a24;--line:#2a3444}}.metric,.panel{{box-shadow:none}}}}
</style>
</head>
<body><main>
<header><div><h1>GlyphRoute</h1><p>Real copy → ordered fallback chain → actionable evidence</p></div><span class="status {status_class}">{status_text}</span></header>
<section class="grid" aria-label="Scan summary">
<div class="metric"><strong>{files}</strong><span>source files</span></div>
<div class="metric"><strong>{fonts}</strong><span>font faces</span></div>
<div class="metric"><strong>{unique}</strong><span>unique chars</span></div>
<div class="metric"><strong>{occurrences}</strong><span>occurrences</span></div>
<div class="metric"><strong>{fallback:.2f}%</strong><span>fallback use</span></div>
<div class="metric"><strong>{missing}/{blank}</strong><span>missing / blank</span></div>
</section>
<section class="panel"><h2>Font route</h2><div class="table-wrap"><table><thead><tr><th>#</th><th>Label</th><th>Family</th><th>Unique</th><th>Uses</th><th>Coverage</th></tr></thead><tbody>{font_rows}</tbody></table></div></section>
<section class="panel"><h2>Character evidence</h2><div class="toolbar"><input id="search" type="search" placeholder="Search Unicode name, source, or font…" aria-label="Search characters"><select id="status" aria-label="Filter by status"><option value="">All statuses</option><option>primary</option><option>fallback</option><option>missing</option><option>blank</option></select></div>
<div class="table-wrap"><table id="routes"><thead><tr><th>Status</th><th>Glyph</th><th>Codepoint</th><th>Name</th><th>Script</th><th>Uses</th><th>Selected font</th><th>First source</th></tr></thead><tbody>{issue_rows}</tbody></table></div></section>
<section class="panel"><h2>Warnings</h2><ul>{warnings}</ul></section>
<footer>Generated by GlyphRoute {version}. Reports contain character-level evidence and relative paths, never full source strings or font bytes.</footer>
<script id="glyphroute-data" type="application/json">{payload}</script>
<script>
const search=document.querySelector("#search"),status=document.querySelector("#status"),rows=[...document.querySelectorAll("#routes tbody tr")];
function filter(){{const q=search.value.trim().toLowerCase(),s=status.value;for(const row of rows)row.hidden=!!((s&&row.dataset.status!==s)||(q&&!row.dataset.search.includes(q)));}}
search.addEventListener("input",filter);status.addEventListener("change",filter);
</script></main></body></html>
"""
