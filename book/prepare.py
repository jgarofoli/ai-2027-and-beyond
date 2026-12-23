#!/usr/bin/env python3
"""Prepare entries/YYYY/*.md into book/build/book-data.json for Typst compilation."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import yaml

BOOK_DIR = Path(__file__).resolve().parent
REPO_ROOT = BOOK_DIR.parent
BUILD_DIR = BOOK_DIR / "build"

MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def _git_short_hash() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(REPO_ROOT),
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return out or "uncommitted"
    except Exception:
        return "uncommitted"


def _smart_quotes(text: str) -> str:
    """Convert straight ASCII quotes in prose to typographic curly quotes."""
    if not text:
        return text
    # Double quotes: opening after start, whitespace, or opening punctuation/dash
    text = re.sub(r'(^|[\s(\[{—–/])"', r"\1“", text)
    text = text.replace('"', "”")
    # Single quotes: decade abbreviations like '90s use right single quote
    text = re.sub(r"(^|[\s(\[{—–/])'(?=\d)", r"\1’", text)
    # Opening single quote before a letter
    text = re.sub(r"(^|[\s(\[{—–/])'", r"\1‘", text)
    # All remaining single quotes / apostrophes
    text = text.replace("'", "’")
    return text


def _parse_entry_md(path: Path) -> Dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.DOTALL)
    if not m:
        raise ValueError(f"Missing YAML frontmatter in {path}")
    fm = yaml.safe_load(m.group(1)) or {}
    body = m.group(2)

    sections: Dict[str, str] = {}
    current_key: str = ""
    buf: List[str] = []
    for line in body.splitlines():
        hm = re.match(r"^##\s+(.+?)\s*$", line)
        if hm:
            if current_key:
                sections[current_key] = "\n".join(buf).strip()
            current_key = hm.group(1).strip().lower()
            buf = []
        else:
            buf.append(line)
    if current_key:
        sections[current_key] = "\n".join(buf).strip()

    def _paras(text: str) -> List[str]:
        return [_smart_quotes(p.strip()) for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]

    # Parse endnote labeled paragraphs
    endnote_raw = sections.get("endnotes", "")
    historical_note = ""
    calibration_note = ""
    extra_note = ""
    for para in _paras(endnote_raw):
        if para.startswith("**Historical note:**"):
            historical_note = para.replace("**Historical note:**", "", 1).strip()
        elif para.startswith("**Calibration:**"):
            calibration_note = para.replace("**Calibration:**", "", 1).strip()
        elif para.startswith("**Aside:**"):
            extra_note = para.replace("**Aside:**", "", 1).strip()

    sources_clean = []
    for s in (fm.get("sources") or []):
        s_copy = dict(s)
        if "title" in s_copy and isinstance(s_copy["title"], str):
            s_copy["title"] = _smart_quotes(s_copy["title"])
        if "outlet" in s_copy and isinstance(s_copy["outlet"], str):
            s_copy["outlet"] = _smart_quotes(s_copy["outlet"])
        sources_clean.append(s_copy)

    iso_date = str(fm["date"])
    d = dt.date.fromisoformat(iso_date)

    present_paras = _paras(sections.get("present", ""))
    past_paras = _paras(sections.get("past", ""))
    future_paras = _paras(sections.get("future", ""))
    forecast_claim = _smart_quotes(str(fm.get("forecast_claim", "")))

    gloss_term = _smart_quotes(str(fm.get("gloss_term", "")).strip())
    gloss_note = _smart_quotes(str(fm.get("gloss_note", "")).strip())
    gloss_target = None
    if gloss_term and gloss_note:
        pat = re.compile(re.escape(gloss_term), re.IGNORECASE)
        for sec_name, plist in (
            ("present", present_paras),
            ("past", past_paras),
            ("future_claim", [forecast_claim]),
            ("future", future_paras),
        ):
            for idx, para in enumerate(plist):
                hit = pat.search(para)
                if hit:
                    gloss_target = {
                        "section": sec_name,
                        "para_idx": idx,
                        "before": para[:hit.start()],
                        "match": hit.group(0),
                        "after": para[hit.end():],
                    }
                    break
            if gloss_target:
                break

    return {
        "date": iso_date,
        "year": d.year,
        "month": d.month,
        "month_name": MONTH_NAMES[d.month],
        "day": d.day,
        "day_of_year": int(fm.get("day_of_year", d.timetuple().tm_yday)),
        "dateline": d.strftime("%a, %b %-d, %Y"),
        "short_date": d.strftime("%b %-d %a"),
        "title": _smart_quotes(str(fm.get("title", ""))),
        "domain": str(fm.get("domain", "")).replace("-", " "),
        "summary": _smart_quotes(str(fm.get("summary", ""))),
        "present_paras": present_paras,
        "past_paras": past_paras,
        "future_paras": future_paras,
        "echo_year": str(fm.get("echo_year", "")),
        "echo_place": str(fm.get("echo_place", "")),
        "echo_subject": str(fm.get("echo_subject", "")),
        "echo_relation": str(fm.get("echo_relation", "")),
        "forecast_claim": forecast_claim,
        "forecast_horizon": str(fm.get("forecast_horizon", "")),
        "forecast_odds_pct": int(fm.get("forecast_odds_pct", 50)),
        "word_count": int(fm.get("word_count", 0)),
        "model": str(fm.get("model", "")),
        "model_label": str(fm.get("model_label", fm.get("model", ""))),
        "gloss_term": gloss_term,
        "gloss_note": gloss_note,
        "gloss_target": gloss_target,
        "sources": sources_clean,
        "historical_note": historical_note,
        "calibration_note": calibration_note,
        "extra_note": extra_note,
    }


def main() -> None:
    book_cfg = yaml.safe_load((BOOK_DIR / "config.yaml").read_text(encoding="utf-8"))
    app_cfg = json.loads((REPO_ROOT / "config.json").read_text(encoding="utf-8"))

    year = int(book_cfg["year"])
    entries_dir = REPO_ROOT / "entries" / str(year)
    md_files = sorted(entries_dir.glob("*.md")) if entries_dir.exists() else []
    entries = [_parse_entry_md(p) for p in md_files]

    months_map: Dict[int, List[Dict[str, Any]]] = {}
    for e in entries:
        months_map.setdefault(e["month"], []).append(e)

    months = []
    for m_num in sorted(months_map.keys()):
        m_entries = months_map[m_num]
        months.append({
            "month": m_num,
            "name": MONTH_NAMES[m_num],
            "count": len(m_entries),
            "entries": m_entries,
        })

    data = {
        "meta": {
            "title": book_cfg["title"],
            "subtitle": book_cfg["subtitle"],
            "author": book_cfg["author"],
            "year": year,
            "edition_note": book_cfg.get("edition_note", ""),
            "version_suffix": book_cfg.get("version_suffix", ""),
            "built_date": dt.date.today().strftime("%B %-d, %Y"),
            "git_commit": _git_short_hash(),
            "entry_count": len(entries),
            "trim": book_cfg.get("trim", {}),
            "section_labels": app_cfg.get(
                "section_labels",
                {"present": "Today", "past": "Precedent", "future": "Forecast"},
            ),
        },
        "months": months,
        "entries": entries,
    }

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    out_path = BUILD_DIR / "book-data.json"
    out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Prepared {len(entries)} entries -> {out_path}")


if __name__ == "__main__":
    main()
