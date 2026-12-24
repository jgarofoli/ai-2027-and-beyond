#!/usr/bin/env python3
"""Prepare entries/YYYY/*.md, entries/2026-bakeoff/, and meta/sources-directory.yaml
into Hugo site/content/ and site/data/ (generated at build time; gitignored)."""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = Path(__file__).resolve().parent
CONTENT_DIR = SITE_DIR / "content"
DATA_DIR = SITE_DIR / "data"

sys.path.insert(0, str(REPO_ROOT / "book"))
import prepare as book_prepare  # reuse exact parser, smart quotes, and sources directory builder


def _site_base_path() -> str:
    """Extract the URL path prefix (e.g. '/ai-2027-and-beyond') from site/hugo.toml."""
    toml_path = SITE_DIR / "hugo.toml"
    if toml_path.exists():
        m = re.search(r'^\s*baseURL\s*=\s*"([^"]+)"', toml_path.read_text(encoding="utf-8"), re.MULTILINE)
        if m:
            return urlparse(m.group(1)).path.rstrip("/")
    return ""


def _render_linked_html(text: str, entry_links: Dict[str, Tuple[str, str]]) -> str:
    """Render a paragraph with [label](entry:<id>) cross-references as HTML hyperlinks."""
    parts: List[str] = []
    for run in book_prepare._parse_linked_para(text):
        if run["type"] == "ref":
            label_html = html.escape(run["text"])
            target = run["target"]
            if target in entry_links:
                href, title = entry_links[target]
                parts.append(f'<a href="{html.escape(href)}" title="{html.escape(title)}">{label_html}</a>')
            else:
                parts.append(label_html)
        else:
            parts.append(html.escape(run["text"]))
    return "".join(parts)


def _render_para_html(para: str, gloss_target: Dict[str, Any] | None, sec: str, idx: int) -> str:
    if gloss_target and gloss_target["section"] == sec and gloss_target["para_idx"] == idx:
        before = html.escape(gloss_target["before"])
        match = html.escape(gloss_target["match"])
        after = html.escape(gloss_target["after"])
        return f'{before}{match}<sup class="gloss-mark">*</sup>{after}'
    return html.escape(para)


def _render_body_html(e: Dict[str, Any]) -> str:
    gt = e.get("gloss_target")
    gnote = e.get("gloss_note", "")
    gterm = e.get("gloss_term", "")
    parts: List[str] = []

    if e["is_essay"]:
        for i, p in enumerate(e["essay_paras"]):
            parts.append(f"<p>{_render_para_html(p, gt, 'essay', i)}</p>")
        claim_html = _render_para_html(e["forecast_claim"], gt, "future_claim", 0)
        parts.append(
            '<aside class="forecast-box">'
            f'<div class="forecast-meta">Forecast &middot; {html.escape(e["forecast_horizon"])} &middot; {e["forecast_odds_pct"]}%</div>'
            f'<p class="forecast-claim">{claim_html}</p>'
            "</aside>"
        )
    else:
        for i, p in enumerate(e["present_paras"]):
            parts.append(f"<p>{_render_para_html(p, gt, 'present', i)}</p>")
        parts.append('<div class="dinkus" aria-hidden="true">* * *</div>')
        for i, p in enumerate(e["past_paras"]):
            parts.append(f"<p>{_render_para_html(p, gt, 'past', i)}</p>")
        parts.append('<div class="dinkus" aria-hidden="true">* * *</div>')
        claim_html = _render_para_html(e["forecast_claim"], gt, "future_claim", 0)
        parts.append(
            '<aside class="forecast-box">'
            f'<div class="forecast-meta">Forecast &middot; {html.escape(e["forecast_horizon"])} &middot; {e["forecast_odds_pct"]}%</div>'
            f'<p class="forecast-claim">{claim_html}</p>'
            "</aside>"
        )
        for i, p in enumerate(e["future_paras"]):
            parts.append(f"<p>{_render_para_html(p, gt, 'future', i)}</p>")

    if gterm and gnote:
        parts.append(
            f'<p class="gloss-note"><sup class="gloss-mark">*</sup> <em>{html.escape(gterm)}:</em> {html.escape(gnote)}</p>'
        )

    return "\n".join(parts)


def _write_hugo_page(out_path: Path, fm: Dict[str, Any], body_html: str) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Hugo supports JSON frontmatter cleanly without YAML escaping pitfalls
    out_path.write_text(json.dumps(fm, indent=2, ensure_ascii=False) + "\n\n" + body_html + "\n", encoding="utf-8")


def main() -> None:
    if CONTENT_DIR.exists():
        shutil.rmtree(CONTENT_DIR)
    if DATA_DIR.exists():
        shutil.rmtree(DATA_DIR)
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    base_path = _site_base_path()
    entry_links: Dict[str, Tuple[str, str]] = {}

    # 1. Load all calendar entries across all year folders (entries/2026/, entries/2027/, ...)
    calendar_entries: List[Dict[str, Any]] = []
    entries_root = REPO_ROOT / "entries"
    for year_dir in sorted(entries_root.iterdir()):
        if not year_dir.is_dir() or not re.fullmatch(r"\d{4}", year_dir.name):
            continue
        for md_path in sorted(year_dir.glob("*.md")):
            calendar_entries.append(book_prepare._parse_entry_md(md_path, is_bakeoff=False))

    for e in calendar_entries:
        entry_links[e["date"]] = (f"{base_path}/entries/{e['date']}/", e["title"])
        body_html = _render_body_html(e)
        fm = {
            "title": e["title"],
            "date": f"{e['date']}T06:00:00-08:00",
            "slug": e["date"],
            "summary": e["summary"],
            "domains": [e["domain_slug"]] if e.get("domain_slug") else [],
            "domain_label": e["domain"],
            "dateline": e["dateline"],
            "short_date": e["short_date"],
            "day_of_year": e["day_of_year"],
            "is_essay": e["is_essay"],
            "length_mode": e["length_mode"],
            "word_count": e["word_count"],
            "model_label": e["model_label"],
            "fact_check": e["fact_check"],
            "forecast_claim": e["forecast_claim"],
            "forecast_horizon": e["forecast_horizon"],
            "forecast_odds_pct": e["forecast_odds_pct"],
            "echo_year": e["echo_year"],
            "echo_place": e["echo_place"],
            "echo_subject": e["echo_subject"],
            "echo_relation": e["echo_relation"],
            "sources": e["sources"],
            "historical_note": e["historical_note"],
            "calibration_note": e["calibration_note"],
            "extra_note": e["extra_note"],
            "in_main_feed": True,
        }
        _write_hugo_page(CONTENT_DIR / "entries" / f"{e['date']}.md", fm, body_html)

    # Section index for /entries/
    _write_hugo_page(
        CONTENT_DIR / "entries" / "_index.md",
        {"title": "Daily Chronicle", "description": "Chronological archive of daily entries."},
        "",
    )

    # 2. Load Calibration Chapter ("Ten Dispatches" + Synthesis) into /calibration/ (kept out of main RSS)
    cal_dir = entries_root / "2026-bakeoff"
    cal_entries: List[Dict[str, Any]] = []
    if cal_dir.exists():
        for md_path in sorted(p for p in cal_dir.glob("*.md") if p.name != "synthesis.md"):
            cal_entries.append(book_prepare._parse_entry_md(md_path, is_bakeoff=True))

        for idx, e in enumerate(cal_entries, start=1):
            entry_links[e["date"]] = (f"{base_path}/calibration/dispatch-{idx:02d}/", e["title"])
            body_html = _render_body_html(e)
            fm = {
                "title": e["title"],
                "date": f"2026-12-23T00:{idx:02d}:00-08:00",
                "weight": idx,
                "slug": f"dispatch-{idx:02d}",
                "summary": e["summary"],
                "domains": [e["domain_slug"]] if e.get("domain_slug") else [],
                "domain_label": e["domain"],
                "dateline": e["dateline"],
                "short_date": e["short_date"],
                "is_calibration": True,
                "is_essay": e["is_essay"],
                "length_mode": e["length_mode"],
                "word_count": e["word_count"],
                "model_label": e["model_label"],
                "fact_check": e["fact_check"],
                "forecast_claim": e["forecast_claim"],
                "forecast_horizon": e["forecast_horizon"],
                "forecast_odds_pct": e["forecast_odds_pct"],
                "sources": e["sources"],
                "historical_note": e["historical_note"],
                "calibration_note": e["calibration_note"],
                "extra_note": e["extra_note"],
                "in_main_feed": False,
            }
            _write_hugo_page(CONTENT_DIR / "calibration" / f"dispatch-{idx:02d}.md", fm, body_html)

        synth_path = cal_dir / "synthesis.md"
        if synth_path.exists():
            import yaml
            sraw = synth_path.read_text(encoding="utf-8")
            sm = re.match(r"^---\n(.*?)\n---\n(.*)$", sraw, re.DOTALL)
            if sm:
                sfm = yaml.safe_load(sm.group(1)) or {}
                sbody = sm.group(2).strip()
                paras = [
                    f"<p>{_render_linked_html(p.strip(), entry_links)}</p>"
                    for p in re.split(r"\n\s*\n", sbody)
                    if p.strip()
                ]
                _write_hugo_page(
                    CONTENT_DIR / "calibration" / "synthesis.md",
                    {
                        "title": book_prepare._smart_quotes(str(sfm.get("title", "Horizontal Synthesis"))),
                        "date": "2026-12-23T00:30:00-08:00",
                        "weight": 99,
                        "slug": "synthesis",
                        "dateline": book_prepare._smart_quotes(str(sfm.get("subtitle", "Horizontal Synthesis · Ten Dispatches"))),
                        "short_date": "Afterword",
                        "summary": book_prepare._smart_quotes(
                            str(
                                sfm.get(
                                    "summary",
                                    "Closed-book horizontal synthesis across the Ten Dispatches.",
                                )
                            )
                        ),
                        "is_calibration": True,
                        "is_synthesis": True,
                        "model_label": str(sfm.get("model_label", "")),
                        "in_main_feed": False,
                    },
                    "\n".join(paras),
                )

        _write_hugo_page(
            CONTENT_DIR / "calibration" / "_index.md",
            {
                "title": "Calibration: Ten Dispatches",
                "description": "Ten continuous-essay dispatches drafted during the December 2026 calibration experiment, independently fact-checked by Claude Opus 5.6, and closed with a horizontal synthesis.",
            },
            "",
        )

    # 2b. Load monthly synthesis posts from entries/syntheses/YYYY-MM.md into /entries/
    synth_dir = entries_root / "syntheses"
    monthly_count = 0
    if synth_dir.exists():
        import yaml
        for md_path in sorted(synth_dir.glob("*.md")):
            sraw = md_path.read_text(encoding="utf-8")
            sm = re.match(r"^---\n(.*?)\n---\n(.*)$", sraw, re.DOTALL)
            if not sm:
                continue
            sfm = yaml.safe_load(sm.group(1)) or {}
            sbody = sm.group(2).strip()
            ym = str(sfm.get("month", md_path.stem)).strip()
            pub_date = str(sfm.get("date", f"{ym}-28")).strip()
            paras = [
                f"<p>{_render_linked_html(p.strip(), entry_links)}</p>"
                for p in re.split(r"\n\s*\n", sbody)
                if p.strip()
            ]
            _write_hugo_page(
                CONTENT_DIR / "entries" / f"{ym}-synthesis.md",
                {
                    "title": book_prepare._smart_quotes(str(sfm.get("title", f"{ym} Synthesis"))),
                    "date": f"{pub_date}T18:00:00-08:00",
                    "slug": f"{ym}-synthesis",
                    "dateline": book_prepare._smart_quotes(str(sfm.get("dateline", f"{ym} · Monthly Synthesis"))),
                    "short_date": book_prepare._smart_quotes(str(sfm.get("short_date", ym))),
                    "domain_label": "Synthesis",
                    "summary": book_prepare._smart_quotes(str(sfm.get("summary", ""))),
                    "is_synthesis": True,
                    "model_label": str(sfm.get("model_label", "")),
                    "in_main_feed": True,
                },
                "\n".join(paras),
            )
            monthly_count += 1

    # 3. Standalone utility pages: /about/, /forecasts/, and /sources/
    _write_hugo_page(
        CONTENT_DIR / "about.md",
        {"title": "About", "layout": "about", "url": "/about/"},
        "",
    )
    _write_hugo_page(
        CONTENT_DIR / "forecasts.md",
        {"title": "Forecasts", "layout": "forecasts", "url": "/forecasts/"},
        "",
    )
    _write_hugo_page(
        CONTENT_DIR / "sources.md",
        {"title": "Directory of Sources", "layout": "sources", "url": "/sources/"},
        "",
    )

    # 4. Data files for /sources/ and /forecasts/
    all_entries = calendar_entries + cal_entries
    sources_dir = book_prepare._build_sources_directory(all_entries)
    (DATA_DIR / "sources.json").write_text(json.dumps(sources_dir, indent=2, ensure_ascii=False), encoding="utf-8")

    forecasts = []
    for e in reversed(calendar_entries):
        forecasts.append({
            "date": e["short_date"],
            "title": e["title"],
            "url": f"entries/{e['date']}/",
            "claim": e["forecast_claim"],
            "horizon": e["forecast_horizon"],
            "odds_pct": e["forecast_odds_pct"],
            "domain": e["domain"],
            "section": "Daily",
        })
    for idx, e in enumerate(cal_entries, start=1):
        forecasts.append({
            "date": e["short_date"],
            "title": e["title"],
            "url": f"calibration/dispatch-{idx:02d}/",
            "claim": e["forecast_claim"],
            "horizon": e["forecast_horizon"],
            "odds_pct": e["forecast_odds_pct"],
            "domain": e["domain"],
            "section": "Calibration",
        })
    (DATA_DIR / "forecasts.json").write_text(json.dumps(forecasts, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"Prepared Hugo site: {len(calendar_entries)} daily entries, "
        f"{len(cal_entries)} calibration dispatches, {len(sources_dir)} sources."
    )


if __name__ == "__main__":
    main()
