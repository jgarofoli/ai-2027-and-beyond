#!/usr/bin/env python3
"""Prepare entries/YYYY/*.md (and optional entries/YYYY-bakeoff/*.md) into book/build/book-data.json."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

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


ENTRY_REF_RE = re.compile(r"\[([^\]]+)\]\(entry:([A-Za-z0-9_-]+)\)")


def _parse_linked_para(text: str) -> List[Dict[str, str]]:
    """Split a paragraph containing [label](entry:<id>) links into typed text/ref runs."""
    runs: List[Dict[str, str]] = []
    pos = 0
    for m in ENTRY_REF_RE.finditer(text):
        if m.start() > pos:
            runs.append({"type": "text", "text": _smart_quotes(text[pos:m.start()])})
        runs.append({
            "type": "ref",
            "text": _smart_quotes(m.group(1)),
            "target": m.group(2),
        })
        pos = m.end()
    if pos < len(text):
        runs.append({"type": "text", "text": _smart_quotes(text[pos:])})
    return runs


def _strip_entry_links(text: str) -> str:
    return _smart_quotes(ENTRY_REF_RE.sub(r"\1", text))


def _smart_quotes(text: str) -> str:
    """Convert straight ASCII quotes in prose to typographic curly quotes."""
    if not text:
        return text
    text = re.sub(r'(^|[\s(\[{—–/])"', r"\1“", text)
    text = text.replace('"', "”")
    text = re.sub(r"(^|[\s(\[{—–/])'(?=\d)", r"\1’", text)
    text = re.sub(r"(^|[\s(\[{—–/])'", r"\1‘", text)
    text = text.replace("'", "’")
    return text


def _parse_entry_md(path: Path, is_bakeoff: bool = False) -> Dict[str, Any]:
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

    endnote_raw = sections.get("endnotes", "")
    historical_note = ""
    calibration_note = ""
    premortem_label = ""
    premortem_note = ""
    extra_note = ""
    for para in _paras(endnote_raw):
        if para.startswith("**Historical note:**"):
            historical_note = para.replace("**Historical note:**", "", 1).strip()
        elif para.startswith("**Calibration:**"):
            calibration_note = para.replace("**Calibration:**", "", 1).strip()
        elif para.startswith("**Premortem"):
            pm = re.match(r"^\*\*(Premortem[^*]*):\*\*\s*(.*)$", para, re.DOTALL)
            if pm:
                premortem_label = pm.group(1).strip()
                premortem_note = pm.group(2).strip()
        elif para.startswith("**Aside:**"):
            extra_note = para.replace("**Aside:**", "", 1).strip()

    sources_clean = []
    for s in (fm.get("sources") or []):
        s_copy = dict(s)
        if "title" in s_copy and isinstance(s_copy["title"], str):
            s_copy["title"] = _smart_quotes(s_copy["title"])
        if "outlet" in s_copy and isinstance(s_copy["outlet"], str):
            s_copy["outlet"] = _smart_quotes(s_copy["outlet"])
        if "note" in s_copy and isinstance(s_copy["note"], str):
            s_copy["note"] = _smart_quotes(s_copy["note"])
        sources_clean.append(s_copy)

    iso_date = str(fm["date"])
    if is_bakeoff:
        d_year = int(fm.get("year", 2026))
        d_month = int(fm.get("month", 12))
        d_day = int(fm.get("day", 23))
        day_of_year = int(fm.get("day_of_year", 1))
        dateline = _smart_quotes(str(fm.get("dateline", iso_date)))
        short_date = _smart_quotes(str(fm.get("short_date", iso_date)))
        running_right = _smart_quotes(str(fm.get("running_right", f"Pair {day_of_year:02d}")))
    else:
        d = dt.date.fromisoformat(iso_date)
        d_year, d_month, d_day = d.year, d.month, d.day
        day_of_year = int(fm.get("day_of_year", d.timetuple().tm_yday))
        dateline = d.strftime("%a, %b %-d, %Y")
        short_date = d.strftime("%b %-d %a")
        running_right = f"Day {day_of_year}"

    is_essay = "essay" in sections or str(fm.get("format", "")).strip() == "essay"
    essay_paras = _paras(sections.get("essay", "")) if is_essay else []
    present_paras = _paras(sections.get("present", ""))
    past_paras = _paras(sections.get("past", ""))
    future_paras = _paras(sections.get("future", ""))
    forecast_claim = _smart_quotes(str(fm.get("forecast_claim", "")))

    gloss_term = _smart_quotes(str(fm.get("gloss_term", "")).strip())
    gloss_note = _smart_quotes(str(fm.get("gloss_note", "")).strip())
    gloss_target = None
    if gloss_term and gloss_note:
        pat = re.compile(re.escape(gloss_term), re.IGNORECASE)
        search_groups = (
            (("essay", essay_paras), ("future_claim", [forecast_claim]))
            if is_essay
            else (
                ("present", present_paras),
                ("past", past_paras),
                ("future_claim", [forecast_claim]),
                ("future", future_paras),
            )
        )
        for sec_name, plist in search_groups:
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

    raw_domain = str(fm.get("domain", "")).strip()
    model_id = str(fm.get("model", "")).strip()
    model_label = str(fm.get("model_label", model_id)).strip()
    fact_check_model = str(fm.get("fact_check_model", "")).strip()
    fact_check_model_label = str(fm.get("fact_check_model_label", "")).strip()
    pricer_model = str(fm.get("pricer_model", "")).strip()
    pricer_model_label = str(fm.get("pricer_model_label", "")).strip()
    models_attribution = _format_models_attribution(
        model_label, fact_check_model_label, pricer_model_label
    )
    return {
        "date": iso_date,
        "year": d_year,
        "month": d_month,
        "month_name": MONTH_NAMES[d_month] if 1 <= d_month <= 12 else "",
        "day": d_day,
        "day_of_year": day_of_year,
        "dateline": dateline,
        "short_date": short_date,
        "running_right": running_right,
        "title": _smart_quotes(str(fm.get("title", ""))),
        "domain_slug": raw_domain,
        "domain": raw_domain.replace("-", " ").title() if raw_domain else "",
        "summary": _smart_quotes(str(fm.get("summary", ""))),
        "is_essay": is_essay,
        "length_mode": str(fm.get("length_mode", "one_page")),
        "essay_paras": essay_paras,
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
        "forecast_odds_author": int(fm["forecast_odds_author"]) if fm.get("forecast_odds_author") is not None else None,
        "forecast_odds_pricer": int(fm["forecast_odds_pricer"]) if fm.get("forecast_odds_pricer") is not None else None,
        "forecast_base_rate_pricer": int(fm["forecast_base_rate_pricer"]) if fm.get("forecast_base_rate_pricer") is not None else None,
        "word_count": int(fm.get("word_count", 0)),
        "model": model_id,
        "model_label": model_label,
        "fact_check_model": fact_check_model,
        "fact_check_model_label": fact_check_model_label,
        "pricer_model": pricer_model,
        "pricer_model_label": pricer_model_label,
        "models_attribution": models_attribution,
        "fact_check": str(fm.get("fact_check", "")),
        "is_bakeoff": is_bakeoff,
        "bakeoff_variant": str(fm.get("bakeoff_variant", "")),
        "gloss_term": gloss_term,
        "gloss_note": gloss_note,
        "gloss_target": gloss_target,
        "sources": sources_clean,
        "historical_note": historical_note,
        "calibration_note": calibration_note,
        "premortem_label": premortem_label,
        "premortem_note": premortem_note,
        "extra_note": extra_note,
    }


def _format_models_attribution(
    author_label: str,
    fact_check_label: str = "",
    pricer_label: str = "",
) -> str:
    """Build a compact role attribution line for Notes & Sources."""
    author = str(author_label or "").strip()
    fc = str(fact_check_label or "").strip()
    fp = str(pricer_label or "").strip()
    if not fc and not fp:
        return author
    parts: List[str] = []
    if author:
        parts.append(f"Drafted by {author}")
    if fc and fp and fc == fp:
        parts.append(f"Verified & priced by {fc}")
    else:
        if fc:
            parts.append(f"Fact-checked by {fc}")
        if fp:
            parts.append(f"Priced by {fp}")
    return " · ".join(parts)


def _build_domains_index(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_domain: Dict[str, List[Dict[str, Any]]] = {}
    for e in entries:
        dom = e.get("domain") or "Uncategorized"
        by_domain.setdefault(dom, []).append({
            "date": e["date"],
            "short_date": e["short_date"],
            "title": e["title"],
            "is_bakeoff": e.get("is_bakeoff", False),
            "bakeoff_variant": e.get("bakeoff_variant", ""),
        })
    return [
        {"domain": dom, "count": len(items), "entries": items}
        for dom, items in sorted(by_domain.items(), key=lambda kv: kv[0].lower())
    ]


def _build_sources_directory(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    dir_path = REPO_ROOT / "meta" / "sources-directory.yaml"
    profiles_raw: Dict[str, Dict[str, Any]] = {}
    if dir_path.exists():
        loaded = yaml.safe_load(dir_path.read_text(encoding="utf-8")) or {}
        profiles_raw = loaded.get("outlets") or {}
    profiles_ci = {k.lower().strip(): (k, v) for k, v in profiles_raw.items()}

    cited: Dict[str, Dict[str, Any]] = {}
    for e in entries:
        # Avoid double-counting bake-off original + rewrite pair for the same story
        if e.get("is_bakeoff") and e.get("bakeoff_variant") == "Original":
            continue
        for s in (e.get("sources") or []):
            outlet = str(s.get("outlet", "")).strip()
            if not outlet:
                continue
            key = outlet.lower()
            host = urlparse(str(s.get("url", ""))).netloc.lower().lstrip("www.")
            if key not in cited:
                cited[key] = {
                    "outlet": outlet,
                    "hosts": set(),
                    "count": 0,
                    "entry_dates": [],
                }
            if host:
                cited[key]["hosts"].add(host)
            cited[key]["count"] += 1
            if e["date"] not in cited[key]["entry_dates"]:
                cited[key]["entry_dates"].append(e["date"])

    rows: List[Dict[str, Any]] = []
    for key, info in sorted(cited.items(), key=lambda kv: kv[1]["outlet"].lower()):
        canon_name, prof = profiles_ci.get(key, (info["outlet"], {}))
        rows.append({
            "outlet": _smart_quotes(canon_name),
            "type": _smart_quotes(str(prof.get("type", "Cited source"))),
            "founded": str(prof.get("founded", "—")),
            "location": _smart_quotes(str(prof.get("location", "—"))),
            "note": _smart_quotes(
                str(prof.get("note", f"Cited online at {', '.join(sorted(info['hosts'])) or 'web'} (profile pending in meta/sources-directory.yaml)."))
            ),
            "hosts": sorted(info["hosts"]),
            "count": info["count"],
            "entry_dates": info["entry_dates"],
        })
    return rows


def _parse_monthly_essay_md(md_path: Path, default_subtitle: str, toc_label: str, label_id: str) -> Optional[Dict[str, Any]]:
    raw = md_path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.DOTALL)
    if not m:
        return None
    sfm = yaml.safe_load(m.group(1)) or {}
    sbody = m.group(2).strip()
    raw_paras = [p.strip() for p in re.split(r"\n\s*\n", sbody) if p.strip()]
    subtitle_src = str(sfm.get("subtitle") or sfm.get("dateline") or default_subtitle)
    model_lbl = str(sfm.get("model_label", "")).strip()
    editor_lbl = str(sfm.get("editor_model_label", "")).strip()
    attr_parts = []
    if model_lbl:
        attr_parts.append(f"Drafted by {model_lbl}")
    if editor_lbl:
        attr_parts.append(f"Commissioned by {editor_lbl}")
    return {
        "id": label_id,
        "toc_label": toc_label,
        "title": _smart_quotes(str(sfm.get("title", "Monthly Essay"))),
        "subtitle": _smart_quotes(subtitle_src),
        "summary": _smart_quotes(str(sfm.get("summary", ""))),
        "model_label": model_lbl,
        "editor_model_label": editor_lbl,
        "models_attribution": " · ".join(attr_parts),
        "paras": [_strip_entry_links(p) for p in raw_paras],
        "para_runs": [_parse_linked_para(p) for p in raw_paras],
    }


def main() -> None:
    book_cfg = yaml.safe_load((BOOK_DIR / "config.yaml").read_text(encoding="utf-8"))
    app_cfg = json.loads((REPO_ROOT / "config.json").read_text(encoding="utf-8"))

    year = int(book_cfg["year"])
    include_monthly_essays = bool(book_cfg.get("include_monthly_essays", True))
    entries_dir = REPO_ROOT / "entries" / str(year)
    md_files = sorted(entries_dir.glob("*.md")) if entries_dir.exists() else []
    entries = [_parse_entry_md(p, is_bakeoff=False) for p in md_files]

    bakeoff_dir = REPO_ROOT / "entries" / f"{year}-bakeoff"
    bakeoff_files = sorted(
        p for p in bakeoff_dir.glob("*.md") if p.name not in {"essay.md", "synthesis.md"}
    ) if bakeoff_dir.exists() else []
    bakeoff_entries = [_parse_entry_md(p, is_bakeoff=True) for p in bakeoff_files]

    bakeoff_essay = None
    cal_essay_path = bakeoff_dir / "essay.md"
    if not cal_essay_path.exists():
        cal_essay_path = bakeoff_dir / "synthesis.md"
    if cal_essay_path.exists():
        bakeoff_essay = _parse_monthly_essay_md(
            cal_essay_path,
            default_subtitle="Closing Essay · Ten Dispatches",
            toc_label="Closing essay",
            label_id="bakeoff-essay",
        )

    essays_dir = REPO_ROOT / "entries" / "essays"
    months_map: Dict[int, List[Dict[str, Any]]] = {}
    for e in entries:
        months_map.setdefault(e["month"], []).append(e)

    months = []
    for m_num in sorted(months_map.keys()):
        m_entries = months_map[m_num]
        ym = f"{year}-{m_num:02d}"
        m_essays: List[Dict[str, Any]] = []
        if include_monthly_essays and essays_dir.exists():
            candidates = sorted(
                p for p in essays_dir.glob(f"{ym}*.md")
                if re.fullmatch(rf"{re.escape(ym)}(?:-\d+)?", p.stem)
            )
            total_m = len(candidates)
            for idx, ep in enumerate(candidates, start=1):
                toc_lbl = "Monthly essay" if total_m == 1 else f"Essay {'I' if idx == 1 else ('II' if idx == 2 else str(idx))}"
                parsed_me = _parse_monthly_essay_md(
                    ep,
                    default_subtitle=f"{MONTH_NAMES[m_num]} {year} · Monthly Essay",
                    toc_label=toc_lbl,
                    label_id=f"essay-{ep.stem}",
                )
                if parsed_me:
                    m_essays.append(parsed_me)

        months.append({
            "month": m_num,
            "name": MONTH_NAMES[m_num],
            "count": len(m_entries),
            "entries": m_entries,
            "essays": m_essays,
        })

    all_entries = entries + bakeoff_entries
    domains_index = _build_domains_index(all_entries)
    sources_directory = _build_sources_directory(all_entries)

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
            "bakeoff_count": len(bakeoff_entries),
            "trim": book_cfg.get("trim", {}),
            "section_labels": app_cfg.get(
                "section_labels",
                {"present": "Today", "past": "Precedent", "future": "Forecast"},
            ),
        },
        "months": months,
        "entries": entries,
        "bakeoff_entries": bakeoff_entries,
        "bakeoff_essay": bakeoff_essay,
        "bakeoff_synthesis": bakeoff_essay,
        "all_entries": all_entries,
        "domains_index": domains_index,
        "sources_directory": sources_directory,
    }

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    out_path = BUILD_DIR / "book-data.json"
    out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"Prepared {len(entries)} calendar entries + {len(bakeoff_entries)} bakeoff entries, "
        f"{len(domains_index)} domains, {len(sources_directory)} sources -> {out_path}"
    )


if __name__ == "__main__":
    main()
