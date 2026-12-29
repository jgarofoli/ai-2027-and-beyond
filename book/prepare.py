#!/usr/bin/env python3
"""Prepare entries/YYYY/*.md (and optional entries/YYYY-bakeoff/*.md) into book/build/book-data.json."""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import yaml

import math_utils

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
INLINE_ITALIC_RE = re.compile(
    r"(?<![A-Za-z0-9_*])\*([^\s*](?:[^*\n]*?[^\s*])?)\*(?![A-Za-z0-9_*])"
)


def _parse_inline_runs(text: str) -> List[Dict[str, str]]:
    """Split prose text into plain, italic, and math runs while ignoring currency and bare math tokens."""
    if not text:
        return []
    runs: List[Dict[str, str]] = []
    for tok in math_utils.split_math_tokens(text):
        if tok["type"] in {"math", "display_math"}:
            tex = tok["tex"]
            runs.append({
                "type": tok["type"],
                "tex": tex,
                "typst": math_utils.latex_to_typst(tex),
            })
            continue
        chunk = tok["text"]
        pos = 0
        for m in INLINE_ITALIC_RE.finditer(chunk):
            if m.start() > pos:
                runs.append({"type": "text", "text": _smart_quotes(chunk[pos:m.start()])})
            runs.append({"type": "italic", "text": _smart_quotes(m.group(1))})
            pos = m.end()
        if pos < len(chunk):
            runs.append({"type": "text", "text": _smart_quotes(chunk[pos:])})
    return runs


def _parse_linked_para(text: str) -> List[Dict[str, str]]:
    """Split a paragraph containing [label](entry:<id>) links and *italic* spans into typed runs."""
    runs: List[Dict[str, str]] = []
    pos = 0
    for m in ENTRY_REF_RE.finditer(text):
        if m.start() > pos:
            runs.extend(_parse_inline_runs(text[pos:m.start()]))
        runs.append({
            "type": "ref",
            "text": _smart_quotes(m.group(1)),
            "target": m.group(2),
        })
        pos = m.end()
    if pos < len(text):
        runs.extend(_parse_inline_runs(text[pos:]))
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
    forecast_ripple = _smart_quotes(str(fm.get("forecast_ripple", "")).strip())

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
                        "before_runs": _parse_inline_runs(para[:hit.start()]),
                        "match": hit.group(0),
                        "after": para[hit.end():],
                        "after_runs": _parse_inline_runs(para[hit.end():]),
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
        "summary_runs": _parse_inline_runs(str(fm.get("summary", ""))),
        "is_essay": is_essay,
        "length_mode": str(fm.get("length_mode", "one_page")),
        "essay_paras": essay_paras,
        "essay_para_runs": [_parse_inline_runs(p) for p in essay_paras],
        "present_paras": present_paras,
        "present_para_runs": [_parse_inline_runs(p) for p in present_paras],
        "past_paras": past_paras,
        "past_para_runs": [_parse_inline_runs(p) for p in past_paras],
        "future_paras": future_paras,
        "future_para_runs": [_parse_inline_runs(p) for p in future_paras],
        "echo_year": str(fm.get("echo_year", "")),
        "echo_place": str(fm.get("echo_place", "")),
        "echo_subject": str(fm.get("echo_subject", "")),
        "echo_relation": str(fm.get("echo_relation", "")),
        "forecast_claim": forecast_claim,
        "forecast_ripple": forecast_ripple,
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
        "historical_note_runs": _parse_inline_runs(historical_note),
        "calibration_note": calibration_note,
        "calibration_note_runs": _parse_inline_runs(calibration_note),
        "premortem_label": premortem_label,
        "premortem_note": premortem_note,
        "premortem_note_runs": _parse_inline_runs(premortem_note),
        "extra_note": extra_note,
        "extra_note_runs": _parse_inline_runs(extra_note),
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


def _parse_sunday_study_md(md_path: Path) -> Optional[Dict[str, Any]]:
    """Parse entries/studies/YYYY-MM-DD.md and its companion meta/sunday-studies/ bundle."""
    raw = md_path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.DOTALL)
    if not m:
        return None
    fm = yaml.safe_load(m.group(1)) or {}
    body = m.group(2)

    sections: Dict[str, str] = {}
    current_key = ""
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

    iso_date = str(fm.get("date", md_path.stem)).strip()
    d = dt.date.fromisoformat(iso_date)
    dateline = _smart_quotes(str(fm.get("dateline", d.strftime("%a, %b %-d, %Y"))))
    short_date = _smart_quotes(str(fm.get("short_date", d.strftime("%b %-d %a"))))
    week_num = int(fm.get("week", d.isocalendar()[1]))

    raw_method_text = sections.get("method", "").strip()
    method_text = _smart_quotes(raw_method_text)
    essay_raw_paras = [p.strip() for p in re.split(r"\n\s*\n", sections.get("essay", "").strip()) if p.strip()]

    endnote_raw = sections.get("endnotes", "")
    raw_model_caveats = ""
    raw_peer_review_endnote = ""
    for para in [p.strip() for p in re.split(r"\n\s*\n", endnote_raw) if p.strip()]:
        if para.startswith("**Model caveats:**"):
            raw_model_caveats = para.replace("**Model caveats:**", "", 1).strip()
        elif para.startswith("**Peer review"):
            pm = re.match(r"^\*\*Peer review[^*]*:\*\*\s*(.*)$", para, re.DOTALL)
            if pm:
                raw_peer_review_endnote = pm.group(1).strip()
    model_caveats = _smart_quotes(raw_model_caveats)
    peer_review_endnote = _smart_quotes(raw_peer_review_endnote)

    meta_rel_dir = str(fm.get("meta_dir", f"meta/sunday-studies/{iso_date}")).strip()
    meta_abs_dir = REPO_ROOT / meta_rel_dir
    manifest: Dict[str, Any] = {}
    peer_review_data: Dict[str, Any] = {}
    results_data: Dict[str, Any] = {}
    svg_web = ""
    fig_print_rel = ""

    if meta_abs_dir.exists():
        mpath = meta_abs_dir / "manifest.json"
        if mpath.exists():
            try:
                manifest = json.loads(mpath.read_text(encoding="utf-8"))
            except Exception:
                manifest = {}
        prpath = meta_abs_dir / "peer-review.json"
        if prpath.exists():
            try:
                peer_review_data = json.loads(prpath.read_text(encoding="utf-8"))
            except Exception:
                peer_review_data = {}
        rpath = meta_abs_dir / "results.json"
        if rpath.exists():
            try:
                results_data = json.loads(rpath.read_text(encoding="utf-8"))
            except Exception:
                results_data = {}
        wpath = meta_abs_dir / "figure-web.svg"
        if wpath.exists():
            svg_web = wpath.read_text(encoding="utf-8")
        ppath = meta_abs_dir / "figure-print.svg"
        if ppath.exists():
            fig_print_rel = f"build/study-figures/{iso_date}-print.svg"

    params_clean = []
    for p in (fm.get("parameters") or []):
        if not isinstance(p, dict):
            continue
        raw_sym = str(p.get("symbol", "")).strip()
        sym_tex = math_utils.normalize_symbol_to_latex(raw_sym)
        val_str = str(p.get("value_or_dist", ""))
        note_str = str(p.get("source_note", ""))
        params_clean.append({
            "name": _smart_quotes(str(p.get("name", ""))),
            "symbol": raw_sym,
            "symbol_tex": sym_tex,
            "symbol_typst": math_utils.latex_to_typst(sym_tex) if sym_tex else "",
            "kind": str(p.get("kind", "prior")).lower(),
            "value_or_dist": _smart_quotes(val_str),
            "value_or_dist_runs": _parse_inline_runs(val_str),
            "units": _smart_quotes(str(p.get("units", ""))),
            "source_label": _smart_quotes(str(p.get("source_label", ""))),
            "source_url": str(p.get("source_url", "")),
            "source_note": _smart_quotes(note_str),
            "source_note_runs": _parse_inline_runs(note_str),
        })

    sources_clean = []
    for s in (fm.get("sources") or []):
        if not isinstance(s, dict):
            continue
        sources_clean.append({
            "title": _smart_quotes(str(s.get("title", ""))),
            "outlet": _smart_quotes(str(s.get("outlet", ""))),
            "date": str(s.get("date", "")),
            "url": str(s.get("url", "")),
            "note": _smart_quotes(str(s.get("note", ""))),
        })

    author_lbl = str(fm.get("model_label", "")).strip()
    editor_lbl = str(fm.get("editor_model_label", "")).strip()
    reviewer_lbl = str(fm.get("reviewer_model_label", "")).strip()
    attr_parts: List[str] = []
    if author_lbl:
        attr_parts.append(f"Modeled & drafted by {author_lbl}")
    if editor_lbl and reviewer_lbl and editor_lbl == reviewer_lbl:
        attr_parts.append(f"Commissioned & peer-model reviewed by {reviewer_lbl}")
    else:
        if editor_lbl:
            attr_parts.append(f"Commissioned by {editor_lbl}")
        if reviewer_lbl:
            attr_parts.append(f"Peer-model reviewed by {reviewer_lbl}")

    raw_table = fm.get("results_table")
    results_table: Optional[Dict[str, Any]] = None
    if isinstance(raw_table, dict) and raw_table.get("columns") and raw_table.get("rows"):
        raw_cap = str(raw_table.get("caption", "")).strip()
        raw_cols = [str(c) for c in raw_table.get("columns") or []]
        raw_rows = [
            [str(cell) for cell in row]
            for row in (raw_table.get("rows") or [])
            if isinstance(row, list)
        ]
        results_table = {
            "caption": _smart_quotes(raw_cap),
            "caption_runs": _parse_inline_runs(raw_cap),
            "columns": [_smart_quotes(c) for c in raw_cols],
            "column_runs": [_parse_inline_runs(c) for c in raw_cols],
            "rows": [[_smart_quotes(cell) for cell in row] for row in raw_rows],
            "row_runs": [[_parse_inline_runs(cell) for cell in row] for row in raw_rows],
        }

    raw_domain = str(fm.get("domain", "")).strip()
    raw_summary_text = str(fm.get("summary", ""))
    raw_verdict_note_text = str(fm.get("verdict_note", ""))
    raw_fig_caption_text = str(fm.get("figure_caption", ""))
    raw_peer_review_note_text = str(fm.get("peer_review_note", "")).strip() or raw_peer_review_endnote
    summary_text = _smart_quotes(raw_summary_text)
    verdict_note_text = _smart_quotes(raw_verdict_note_text)
    fig_caption_text = _smart_quotes(raw_fig_caption_text)
    peer_review_note_text = _smart_quotes(raw_peer_review_note_text)
    return {
        "id": f"study-{iso_date}",
        "date": iso_date,
        "year": d.year,
        "month": d.month,
        "month_name": MONTH_NAMES[d.month] if 1 <= d.month <= 12 else "",
        "day": d.day,
        "week": week_num,
        "dateline": dateline,
        "short_date": short_date,
        "title": _smart_quotes(str(fm.get("title", f"Sunday Study ({iso_date})"))),
        "summary": summary_text,
        "summary_runs": _parse_inline_runs(raw_summary_text),
        "target_entry": str(fm.get("target_entry", "")).strip(),
        "target_title": _smart_quotes(str(fm.get("target_title", ""))),
        "domain_slug": raw_domain,
        "domain": raw_domain.replace("-", " ").title() if raw_domain else "",
        "method_family": str(fm.get("method_family", "")).strip(),
        "method_label": _smart_quotes(str(fm.get("method_label", "Quantitative Study"))),
        "method_summary": method_text,
        "method_summary_runs": _parse_inline_runs(raw_method_text),
        "seed": int(fm.get("seed", manifest.get("seed", 0) or 0)),
        "word_count": int(fm.get("word_count", 0)),
        "verdict_direction": str(fm.get("verdict_direction", "")).strip(),
        "verdict_note": verdict_note_text,
        "verdict_note_runs": _parse_inline_runs(raw_verdict_note_text),
        "figure_caption": fig_caption_text,
        "figure_caption_runs": _parse_inline_runs(raw_fig_caption_text),
        "results_table": results_table,
        "figure_print_rel": fig_print_rel,
        "figure_print_abs": str(meta_abs_dir / "figure-print.svg") if (meta_abs_dir / "figure-print.svg").exists() else "",
        "figure_web_svg": svg_web,
        "meta_dir": meta_rel_dir,
        "peer_review": str(fm.get("peer_review", "pass")).strip(),
        "peer_review_rounds": int(fm.get("peer_review_rounds", 1)),
        "peer_review_note": peer_review_note_text,
        "peer_review_note_runs": _parse_inline_runs(raw_peer_review_note_text),
        "model_caveats": model_caveats,
        "model_caveats_runs": _parse_inline_runs(raw_model_caveats),
        "model_label": author_lbl,
        "editor_model_label": editor_lbl,
        "reviewer_model_label": reviewer_lbl,
        "models_attribution": " · ".join(attr_parts),
        "parameters": params_clean,
        "sources": sources_clean,
        "paras": [_strip_entry_links(p) for p in essay_raw_paras],
        "para_runs": [_parse_linked_para(p) for p in essay_raw_paras],
        "manifest": manifest,
        "peer_review_data": peer_review_data,
        "results": results_data,
    }


def main() -> None:
    book_cfg = yaml.safe_load((BOOK_DIR / "config.yaml").read_text(encoding="utf-8"))
    app_cfg = json.loads((REPO_ROOT / "config.json").read_text(encoding="utf-8"))

    year = int(book_cfg["year"])
    include_monthly_essays = bool(book_cfg.get("include_monthly_essays", True))
    include_sunday_studies = bool(book_cfg.get("include_sunday_studies", True))
    entries_dir = REPO_ROOT / "entries" / str(year)
    md_files = sorted(entries_dir.glob("*.md")) if entries_dir.exists() else []
    entries = [_parse_entry_md(p, is_bakeoff=False) for p in md_files]

    # Load Sunday Studies for this year and copy grayscale print SVGs into book/build/study-figures/
    studies_dir = REPO_ROOT / "entries" / "studies"
    studies: List[Dict[str, Any]] = []
    studies_by_date: Dict[str, Dict[str, Any]] = {}
    fig_stage_dir = BUILD_DIR / "study-figures"
    if fig_stage_dir.exists():
        shutil.rmtree(fig_stage_dir)
    if include_sunday_studies and studies_dir.exists():
        for sp in sorted(studies_dir.glob(f"{year}-*.md")):
            parsed_s = _parse_sunday_study_md(sp)
            if not parsed_s:
                continue
            src_svg = Path(parsed_s["figure_print_abs"]) if parsed_s.get("figure_print_abs") else None
            if src_svg and src_svg.exists():
                fig_stage_dir.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src_svg, fig_stage_dir / f"{parsed_s['date']}-print.svg")
            else:
                parsed_s["figure_print_rel"] = ""
            # Keep book-data.json compact for Typst by omitting web-only/raw blobs
            compact_s = {
                k: v
                for k, v in parsed_s.items()
                if k not in {"figure_web_svg", "figure_print_abs", "peer_review_data", "results"}
            }
            compact_s["model_sha256_short"] = str(((parsed_s.get("manifest") or {}).get("sha256") or {}).get("model.py", ""))[:12]
            compact_s.pop("manifest", None)
            studies.append(compact_s)
            studies_by_date[compact_s["date"]] = compact_s

    for e in entries:
        e["sunday_study"] = studies_by_date.get(e["date"])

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

    entry_dates_set = {e["date"] for e in entries}
    orphan_studies_by_month: Dict[int, List[Dict[str, Any]]] = {}
    for s in studies:
        if s["date"] not in entry_dates_set:
            orphan_studies_by_month.setdefault(s["month"], []).append(s)

    months = []
    for m_num in sorted(set(months_map.keys()) | set(orphan_studies_by_month.keys())):
        m_entries = months_map.get(m_num, [])
        m_orphan_studies = orphan_studies_by_month.get(m_num, [])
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
            "orphan_studies": m_orphan_studies,
            "essays": m_essays,
        })

    all_entries = entries + bakeoff_entries
    domains_index = _build_domains_index(all_entries)
    sources_directory = _build_sources_directory(all_entries + studies)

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
            "study_count": len(studies),
            "bakeoff_count": len(bakeoff_entries),
            "trim": book_cfg.get("trim", {}),
            "section_labels": app_cfg.get(
                "section_labels",
                {"present": "Today", "past": "Precedent", "future": "Forecast"},
            ),
        },
        "months": months,
        "entries": entries,
        "studies": studies,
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
        f"Prepared {len(entries)} calendar entries + {len(studies)} Sunday studies + "
        f"{len(bakeoff_entries)} bakeoff entries, {len(domains_index)} domains, "
        f"{len(sources_directory)} sources -> {out_path}"
    )


if __name__ == "__main__":
    main()
