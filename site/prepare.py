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
sys.path.insert(0, str(REPO_ROOT / "runner"))
import daily as daily_runner  # reuse exact model label formatter
import math_utils
import prepare as book_prepare  # reuse exact parser, smart quotes, and sources directory builder


UPDATE_KIND_LABELS = {
    "model-change": "Model Update",
    "editorial": "Editorial Update",
    "skill": "Skill Update",
    "pipeline": "Pipeline Update",
}

ROLE_LABELS = {
    "drafter": "Drafting",
    "morning_editor": "Story Commissioning",
    "fact_checker": "Fact-Checking",
    "pricer": "Forecast Pricing",
    "essayist": "Monthly Essay",
    "monthly_editor": "Monthly Essay Editor",
    "synthesizer": "Monthly Essay",
    "charter": "Editorial Charter",
    "editorial": "Editorial",
    "skill": "Skill",
    "pipeline": "Pipeline",
    "site": "Site",
    "book": "Print Book",
}


def _site_base_path() -> str:
    """Extract the URL path prefix (e.g. '/ai-2027-and-beyond') from site/hugo.toml."""
    toml_path = SITE_DIR / "hugo.toml"
    if toml_path.exists():
        m = re.search(r'^\s*baseURL\s*=\s*"([^"]+)"', toml_path.read_text(encoding="utf-8"), re.MULTILINE)
        if m:
            return urlparse(m.group(1)).path.rstrip("/")
    return ""


def _render_math_html(tex: str, display: bool = False) -> str:
    """Render LaTeX math with KaTeX data-tex hook and clean HTML/Unicode fallback (for RSS & no-JS)."""
    fallback = math_utils.latex_to_html_fallback(tex)
    tag = "div" if display else "span"
    cls = "math-display" if display else "math-inline"
    return f'<{tag} class="{cls}" data-tex="{html.escape(tex, quote=True)}"><span class="math-fallback">{fallback}</span></{tag}>'


def _render_runs_html(
    runs: List[Dict[str, str]],
    entry_links: Dict[str, Tuple[str, str]] | None = None,
) -> str:
    """Render pre-parsed inline runs (text, italic, math, display_math, ref) to HTML."""
    parts: List[str] = []
    for run in runs:
        rtype = run.get("type", "text")
        if rtype == "math":
            parts.append(_render_math_html(run["tex"], display=False))
        elif rtype == "display_math":
            parts.append(_render_math_html(run["tex"], display=True))
        elif rtype == "ref":
            label_html = html.escape(run["text"])
            target = run["target"]
            if entry_links and target in entry_links:
                href, title = entry_links[target]
                parts.append(f'<a href="{html.escape(href)}" title="{html.escape(title)}">{label_html}</a>')
            else:
                parts.append(label_html)
        elif rtype == "italic":
            parts.append(f"<em>{html.escape(run['text'])}</em>")
        else:
            parts.append(html.escape(run["text"]))
    return "".join(parts)


def _render_inline_html(text: str) -> str:
    """Escape prose for HTML and render safe inline *italic* and LaTeX math spans."""
    if not text:
        return ""
    return _render_runs_html(book_prepare._parse_inline_runs(text))


def _render_linked_html(text: str, entry_links: Dict[str, Tuple[str, str]]) -> str:
    """Render a paragraph with [label](entry:<id>) cross-references, *italics*, and LaTeX math as HTML."""
    return _render_runs_html(book_prepare._parse_linked_para(text), entry_links=entry_links)


INLINE_TOKEN_RE = re.compile(
    r"(`[^`]+`|\[[^\]]+\]\((?:entry:[A-Za-z0-9_-]+|page:[A-Za-z0-9_./#-]+|https?://[^)\s]+|/[A-Za-z0-9_./#-]+)\)|\*\*[^*]+\*\*|\*[^*]+\*)"
)


def _render_update_inline(
    text: str,
    entry_links: Dict[str, Tuple[str, str]],
    base_path: str = "",
) -> str:
    """Render lightweight inline Markdown (entry/page/https links, bold, italic, code) safely."""
    parts: List[str] = []
    pos = 0
    for m in INLINE_TOKEN_RE.finditer(text):
        if m.start() > pos:
            parts.append(html.escape(book_prepare._smart_quotes(text[pos:m.start()])))
        tok = m.group(0)
        if tok.startswith("`") and tok.endswith("`"):
            parts.append(f"<code>{html.escape(tok[1:-1])}</code>")
        elif tok.startswith("**") and tok.endswith("**"):
            parts.append(f"<strong>{html.escape(book_prepare._smart_quotes(tok[2:-2]))}</strong>")
        elif tok.startswith("*") and tok.endswith("*"):
            parts.append(f"<em>{html.escape(book_prepare._smart_quotes(tok[1:-1]))}</em>")
        elif tok.startswith("["):
            lm = re.match(r"^\[([^\]]+)\]\(([^)]+)\)$", tok)
            if lm:
                label = html.escape(book_prepare._smart_quotes(lm.group(1)))
                dest = lm.group(2)
                if dest.startswith("entry:"):
                    target = dest[len("entry:"):]
                    if target in entry_links:
                        href, title = entry_links[target]
                        parts.append(f'<a href="{html.escape(href)}" title="{html.escape(title)}">{label}</a>')
                    else:
                        parts.append(label)
                elif dest.startswith("page:"):
                    rel = dest[len("page:"):].lstrip("/")
                    href = f"{base_path}/{rel}"
                    parts.append(f'<a href="{html.escape(href)}">{label}</a>')
                elif dest.startswith("/"):
                    parts.append(f'<a href="{html.escape(dest)}">{label}</a>')
                else:
                    parts.append(f'<a href="{html.escape(dest)}" rel="noopener">{label}</a>')
            else:
                parts.append(html.escape(tok))
        pos = m.end()
    if pos < len(text):
        parts.append(html.escape(book_prepare._smart_quotes(text[pos:])))
    return "".join(parts)


def _render_update_body_html(
    body: str,
    changes: List[Dict[str, Any]],
    effective_from: str,
    entry_links: Dict[str, Tuple[str, str]],
    base_path: str = "",
) -> str:
    """Render an update post's optional changes strip and Markdown body (paragraphs + bullet lists)."""
    parts: List[str] = []
    if changes:
        meta_bits = ["Changes"]
        if effective_from:
            try:
                eff_d = dt.date.fromisoformat(effective_from)
                meta_bits.append(f"Effective {eff_d.strftime('%b %-d, %Y')}")
            except ValueError:
                meta_bits.append(f"Effective {effective_from}")
        items_html: List[str] = []
        for ch in changes:
            if not isinstance(ch, dict):
                continue
            role_raw = str(ch.get("role", "")).strip()
            role_lbl = ROLE_LABELS.get(role_raw.lower(), role_raw.replace("_", " ").title() or "Change")
            frm = str(ch.get("from", "")).strip()
            to = str(ch.get("to", "")).strip()
            note = str(ch.get("note", "")).strip()
            if frm and to:
                detail = f"{html.escape(book_prepare._smart_quotes(frm))} &rarr; {html.escape(book_prepare._smart_quotes(to))}"
            elif to:
                detail = html.escape(book_prepare._smart_quotes(to))
            elif note:
                detail = html.escape(book_prepare._smart_quotes(note))
            else:
                continue
            items_html.append(f"<li><strong>{html.escape(role_lbl)}:</strong> {detail}</li>")
        if items_html:
            parts.append(
                '<aside class="update-changes">'
                f'<div class="update-changes-meta">{" &middot; ".join(html.escape(b) for b in meta_bits)}</div>'
                f'<ul>{"".join(items_html)}</ul>'
                "</aside>"
            )

    for block in re.split(r"\n\s*\n", body.strip()):
        block = block.strip()
        if not block:
            continue
        lines = [ln.rstrip() for ln in block.splitlines() if ln.strip()]
        if all(re.match(r"^[-*]\s+", ln) for ln in lines):
            lis = []
            for ln in lines:
                stripped = re.sub(r"^[-*]\s+", "", ln).strip()
                lis.append(f"<li>{_render_update_inline(stripped, entry_links, base_path=base_path)}</li>")
            parts.append("<ul>\n" + "\n".join(lis) + "\n</ul>")
        else:
            joined = " ".join(ln.strip() for ln in lines)
            parts.append(f"<p>{_render_update_inline(joined, entry_links, base_path=base_path)}</p>")
    return "\n".join(parts)


def _render_para_html(para: str, gloss_target: Dict[str, Any] | None, sec: str, idx: int) -> str:
    if gloss_target and gloss_target["section"] == sec and gloss_target["para_idx"] == idx:
        before = _render_inline_html(gloss_target["before"])
        match = html.escape(gloss_target["match"])
        after = _render_inline_html(gloss_target["after"])
        return f'{before}{match}<sup class="gloss-mark">*</sup>{after}'
    return _render_inline_html(para)


def _render_body_html(e: Dict[str, Any]) -> str:
    gt = e.get("gloss_target")
    gnote = e.get("gloss_note", "")
    gterm = e.get("gloss_term", "")
    parts: List[str] = []

    if e["is_essay"]:
        for i, p in enumerate(e["essay_paras"]):
            parts.append(f"<p>{_render_para_html(p, gt, 'essay', i)}</p>")
        claim_html = _render_para_html(e["forecast_claim"], gt, "future_claim", 0)
        ripple_txt = str(e.get("forecast_ripple", "")).strip()
        ripple_html = (
            f'<p class="forecast-ripple"><span class="forecast-ripple-label">Further out:</span> {_render_inline_html(ripple_txt)}</p>'
            if ripple_txt
            else ""
        )
        parts.append(
            '<aside class="forecast-box">'
            f'<div class="forecast-meta">Forecast &middot; {html.escape(e["forecast_horizon"])} &middot; {e["forecast_odds_pct"]}%</div>'
            f'<p class="forecast-claim">{claim_html}</p>'
            f"{ripple_html}"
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
        ripple_txt = str(e.get("forecast_ripple", "")).strip()
        ripple_html = (
            f'<p class="forecast-ripple"><span class="forecast-ripple-label">Further out:</span> {_render_inline_html(ripple_txt)}</p>'
            if ripple_txt
            else ""
        )
        parts.append(
            '<aside class="forecast-box">'
            f'<div class="forecast-meta">Forecast &middot; {html.escape(e["forecast_horizon"])} &middot; {e["forecast_odds_pct"]}%</div>'
            f'<p class="forecast-claim">{claim_html}</p>'
            f"{ripple_html}"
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


def _build_current_stack(calendar_entries: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Derive the active pipeline stack by role from config.json + latest resolved entry metadata."""
    cfg = json.loads((REPO_ROOT / "config.json").read_text(encoding="utf-8"))
    drafter_cfg = str(cfg.get("model", "")).strip()
    fc_cfg = cfg.get("fact_check", {}) or {}
    fp_cfg = cfg.get("forecast_pricing", {}) or {}

    drafter_label = daily_runner._format_model_label(drafter_cfg)
    fc_label = daily_runner._format_model_label(
        str(fc_cfg.get("model", "")), effort=str(fc_cfg.get("effort", ""))
    )
    fp_label = daily_runner._format_model_label(
        str(fp_cfg.get("model", "")), effort=str(fp_cfg.get("effort", ""))
    )

    # Prefer latest concrete resolved labels from published calendar entries when present
    for e in reversed(calendar_entries):
        if e.get("fact_check_model_label"):
            fc_label = e["fact_check_model_label"]
            break
    for e in reversed(calendar_entries):
        if e.get("pricer_model_label"):
            fp_label = e["pricer_model_label"]
            break

    md_cfg = cfg.get("morning_desk", {}) or {}
    fe_cfg = cfg.get("forecast_editor", {}) or {}
    se_cfg = cfg.get("sub_editor", {}) or {}
    ss_cfg = cfg.get("sunday_study", {}) or {}
    me_cfg = cfg.get("monthly_essay", {}) or {}

    def _resolve_critic_label(model_id: str, effort: str) -> str:
        lbl = daily_runner._format_model_label(model_id, effort=effort)
        if (
            fc_label
            and model_id.strip() == str(fc_cfg.get("model", "")).strip()
            and effort.strip() == str(fc_cfg.get("effort", "")).strip()
        ):
            return fc_label
        return lbl

    md_label = _resolve_critic_label(
        str(md_cfg.get("editor_model", "")), str(md_cfg.get("editor_effort", ""))
    )
    fe_label = _resolve_critic_label(
        str(fe_cfg.get("model", "")), str(fe_cfg.get("effort", ""))
    )
    se_label = _resolve_critic_label(
        str(se_cfg.get("model", "")), str(se_cfg.get("effort", ""))
    )
    ss_editor_label = _resolve_critic_label(
        str(ss_cfg.get("editor_model", "")), str(ss_cfg.get("editor_effort", ""))
    )
    ss_reviewer_label = _resolve_critic_label(
        str(ss_cfg.get("reviewer_model", "")), str(ss_cfg.get("reviewer_effort", ""))
    )
    if ss_editor_label and ss_reviewer_label and ss_editor_label != ss_reviewer_label:
        ss_critic_label = f"{ss_editor_label} / {ss_reviewer_label}"
    else:
        ss_critic_label = ss_reviewer_label or ss_editor_label or fc_label or "Opus"

    me_editor_label = _resolve_critic_label(
        str(me_cfg.get("editor_model", "")), str(me_cfg.get("editor_effort", ""))
    )
    me_model = (
        f"{drafter_label or drafter_cfg} / {me_editor_label}"
        if (me_cfg.get("editor_enabled", True) and me_editor_label)
        else (drafter_label or drafter_cfg)
    )

    return [
        {
            "role": "Story Scouting & Drafting",
            "model": drafter_label or drafter_cfg,
            "notes": "Scouts three verified leads across distinct domains (via live web search, curated RSS feeds, and the 96-hour runner-up queue), then researches primary documents and drafts the commissioned entry.",
        },
        {
            "role": "Story Commissioning",
            "model": md_label if md_cfg.get("enabled", True) else "Disabled",
            "notes": "Evaluates the vetted three-pitch slate closed-slate, commissions one primary story plus a backup pitch, and banks at most one runner-up into the 96-hour queue.",
        },
        {
            "role": "Independent Fact-Check",
            "model": fc_label or "Disabled",
            "notes": "Cross-model audit with live web search across the essay body, footnote gloss, and endnotes, looping up to three scope-locked revision rounds or holding publication for human review.",
        },
        {
            "role": "Forecast Editor",
            "model": fe_label if fe_cfg.get("enabled", True) else "Disabled",
            "notes": "Gate-first closed-book triage ensuring each priced forecast is an active-voice, single-clause everyday shift (triggering closed-book author recalibration only when reframed) alongside an unpriced Further out second-order ripple.",
        },
        {
            "role": "Blind Forecast Pricing",
            "model": fp_label or "Disabled",
            "notes": "Independent outside-view pricing pass with live web search—essay and author odds hidden—combined with the author’s estimate in log-odds.",
        },
        {
            "role": "Sub-Editor (Standfirsts)",
            "model": se_label if se_cfg.get("enabled", True) else "Disabled",
            "notes": "Closed-book post-verification deck editor crafting non-echoing, jargon-free standfirsts (and optional headline polish) across daily entries, Sunday Studies, and Monthly Essays.",
        },
        {
            "role": "Sunday Studies",
            "model": f"{drafter_label or drafter_cfg} / {ss_critic_label}" if ss_cfg.get("enabled", True) else "Disabled",
            "notes": "Weekly quantitative stress test: splits bounded empirical parameter research from closed-book model.py authoring in an AST-audited deterministic sandbox with SVG charts; commissioned and two-track peer-model reviewed (code/math + citations/prose) across up to three rounds.",
        },
        {
            "role": "Monthly Essays",
            "model": me_model,
            "notes": "Closed-book month-end column (no web search) anchored in 2–4 focal entries: three-pitch slate, cross-model commissioning (1 essay by default; hard cap 2 under a four-part orthogonality gate), and context-isolated 700–900 word drafting.",
        },
    ]


def _format_monthly_attribution(sfm: Dict[str, Any]) -> str:
    author_lbl = str(sfm.get("model_label", "")).strip()
    editor_lbl = str(sfm.get("editor_model_label", "")).strip()
    parts: List[str] = []
    if author_lbl:
        parts.append(f"Drafted by {author_lbl}")
    if editor_lbl:
        parts.append(f"Commissioned by {editor_lbl}")
    return " · ".join(parts)


def _render_study_body_html(
    s: Dict[str, Any],
    entry_links: Dict[str, Tuple[str, str]],
    repo_url: str,
) -> str:
    parts: List[str] = []
    target_id = s["target_entry"]
    target_title = s["target_title"] or target_id
    if target_id in entry_links:
        thref, _ = entry_links[target_id]
        target_anchor = f'<a href="{html.escape(thref)}">{html.escape(target_id)}: {html.escape(target_title)}</a>'
    else:
        target_anchor = f'{html.escape(target_id)}: {html.escape(target_title)}'

    parts.append(
        '<aside class="study-revisit">'
        f'<div><strong>Revisiting:</strong> {target_anchor}</div>'
        f'<div class="study-revisit-meta">Method: {html.escape(s["method_label"])} &middot; '
        f'Peer-model review: {html.escape(s["peer_review"])} ({s["peer_review_rounds"]} '
        f'{"round" if s["peer_review_rounds"] == 1 else "rounds"}) &middot; '
        f'Seed <code>{s["seed"]}</code></div>'
        '</aside>'
    )

    # Essay paragraphs with linked cross-references, inline italics, and math
    for raw_p in s["para_runs"]:
        parts.append(f"<p>{_render_runs_html(raw_p, entry_links=entry_links)}</p>")

    # Inline deterministic SVG figure
    if s.get("figure_web_svg"):
        cap = _render_runs_html(s["figure_caption_runs"]) if s.get("figure_caption_runs") else _render_inline_html(s.get("figure_caption", ""))
        parts.append(
            '<figure class="study-figure">'
            f'<div class="study-figure-svg">{s["figure_web_svg"]}</div>'
            + (f"<figcaption>{cap}</figcaption>" if cap else "")
            + "</figure>"
        )

    # Compact Key Results Table (optional)
    rtbl = s.get("results_table")
    if isinstance(rtbl, dict) and rtbl.get("columns") and rtbl.get("rows"):
        t_parts = ['<section class="study-results-block">']
        if rtbl.get("caption"):
            cap_html = _render_runs_html(rtbl["caption_runs"]) if rtbl.get("caption_runs") else _render_inline_html(rtbl["caption"])
            t_parts.append(f'<div class="study-results-caption">{cap_html}</div>')
        t_parts.append('<div class="table-wrap"><table class="data-table study-results-table"><thead><tr>')
        col_runs = rtbl.get("column_runs")
        for c_idx, col in enumerate(rtbl["columns"]):
            cls = ' class="num"' if c_idx > 0 else ""
            col_html = _render_runs_html(col_runs[c_idx]) if col_runs else _render_inline_html(str(col))
            t_parts.append(f"<th{cls}>{col_html}</th>")
        t_parts.append("</tr></thead><tbody>")
        row_runs = rtbl.get("row_runs")
        for r_idx, row in enumerate(rtbl["rows"]):
            t_parts.append("<tr>")
            for c_idx, cell in enumerate(row):
                cell_html = _render_runs_html(row_runs[r_idx][c_idx]) if row_runs else _render_inline_html(str(cell))
                if c_idx == 0:
                    t_parts.append(f"<td><strong>{cell_html}</strong></td>")
                else:
                    t_parts.append(f'<td class="num nowrap">{cell_html}</td>')
            t_parts.append("</tr>")
        t_parts.append("</tbody></table></div></section>")
        parts.append("".join(t_parts))

    # Study Verdict callout
    if s.get("verdict_note"):
        vdir = html.escape(s.get("verdict_direction", "").upper() or "FINDING")
        v_html = _render_runs_html(s["verdict_note_runs"]) if s.get("verdict_note_runs") else _render_inline_html(s["verdict_note"])
        parts.append(
            '<aside class="forecast-box study-verdict">'
            f'<div class="forecast-meta">Study Verdict &middot; {vdir}</div>'
            f'<p class="forecast-claim">{v_html}</p>'
            "</aside>"
        )

    # Visible Method & Model Inputs section
    if s.get("method_summary") or s.get("parameters"):
        m_parts = ['<section class="study-method">', "<h2>Method &amp; Model Inputs</h2>"]
        if s.get("method_summary"):
            m_html = _render_runs_html(s["method_summary_runs"]) if s.get("method_summary_runs") else _render_inline_html(s["method_summary"])
            m_parts.append(f"<p>{m_html}</p>")
        params = s.get("parameters") or []
        if params:
            m_parts.append('<dl class="study-params-list">')
            for p in params:
                kind = str(p.get("kind", "prior")).lower()
                badge_cls = "kind-empirical" if kind == "empirical" else "kind-prior"
                sym_tex = p.get("symbol_tex") or math_utils.normalize_symbol_to_latex(p.get("symbol", ""))
                sym = f' <span class="study-param-symbol">({_render_math_html(sym_tex, display=False)})</span>' if sym_tex else ""
                val_str = _render_runs_html(p["value_or_dist_runs"]) if p.get("value_or_dist_runs") else _render_inline_html(p.get("value_or_dist", ""))
                units_html = f' <span class="study-units">({html.escape(p["units"])})</span>' if p.get("units") else ""
                src_lbl = html.escape(p.get("source_label") or ("Primary source" if kind == "empirical" else "Model prior"))
                if p.get("source_url"):
                    src_html = f'<a href="{html.escape(p["source_url"])}" rel="noopener">{src_lbl}</a>'
                else:
                    src_html = src_lbl
                note_inner = _render_runs_html(p["source_note_runs"]) if p.get("source_note_runs") else _render_inline_html(p.get("source_note", ""))
                note_html = (
                    f'<p class="study-param-note">{note_inner}</p>'
                    if note_inner
                    else ""
                )
                m_parts.append(
                    "<dt>"
                    f'<span class="study-param-name"><strong>{html.escape(p.get("name", ""))}</strong>{sym}</span>'
                    f'<span class="study-kind-badge {badge_cls}">{html.escape(kind)}</span>'
                    "</dt>"
                    "<dd>"
                    f'<div class="study-param-val">{val_str}{units_html}</div>'
                    f'<div class="study-param-src"><strong>Source:</strong> {src_html}</div>'
                    f"{note_html}"
                    "</dd>"
                )
            m_parts.append("</dl>")
        m_parts.append("</section>")
        parts.append("\n".join(m_parts))

    # Collapsible Peer Review Trace & Reproducible Code drawer
    meta_rel = s.get("meta_dir") or f"meta/sunday-studies/{s['date']}"
    repo_base = repo_url.rstrip("/")
    tree_url = f"{repo_base}/tree/main/{meta_rel}"
    blob_base = f"{repo_base}/blob/main/{meta_rel}"
    manifest = s.get("manifest") or {}
    pr_data = s.get("peer_review_data") or {}
    rounds = pr_data.get("rounds") or []
    rt = manifest.get("runtime") or {}
    sha = manifest.get("sha256") or {}

    audit_parts = [
        '<details class="study-audit">',
        "<summary>Peer-Model Review Trace &amp; Reproducible Code</summary>",
        '<div class="study-audit-body">',
        '<p class="study-audit-links">'
        f'Public artifacts: <a href="{html.escape(blob_base + "/model.py")}" rel="noopener"><code>model.py</code></a> &middot; '
        f'<a href="{html.escape(blob_base + "/results.json")}" rel="noopener"><code>results.json</code></a> &middot; '
        f'<a href="{html.escape(blob_base + "/peer-review.md")}" rel="noopener"><code>peer-review.md</code></a> &middot; '
        f'<a href="{html.escape(blob_base + "/slate-and-commission.json")}" rel="noopener"><code>slate-and-commission.json</code></a> &middot; '
        f'<a href="{html.escape(blob_base + "/figure-print.svg")}" rel="noopener"><code>figure-print.svg</code></a> &middot; '
        f'<a href="{html.escape(tree_url)}" rel="noopener">Full folder on GitHub &rarr;</a>'
        "</p>",
        f'<p class="study-audit-cmd">Verify locally (zero API keys): '
        f'<code>python3 runner/verify_study.py {html.escape(s["date"])}</code></p>',
    ]
    if rt or sha:
        py_v = html.escape(str(rt.get("python_version", "")))
        m_sha = html.escape(str(sha.get("model.py", ""))[:12])
        r_sha = html.escape(str(sha.get("results.json", ""))[:12])
        audit_parts.append(
            f'<p class="study-audit-meta">Seed <code>{s["seed"]}</code>'
            + (f" &middot; Python <code>{py_v}</code>" if py_v else "")
            + (f" &middot; <code>model.py</code> SHA-256 <code>{m_sha}…</code>" if m_sha else "")
            + (f" &middot; <code>results.json</code> SHA-256 <code>{r_sha}…</code>" if r_sha else "")
            + "</p>"
        )
    if rounds:
        audit_parts.append('<ol class="study-review-rounds">')
        for r in rounds:
            rev = r.get("review") or {}
            mc = rev.get("method_and_code_review") or {}
            ep = rev.get("empirical_and_prose_review") or {}
            verdict_s = html.escape(str(rev.get("verdict", "")))
            mc_sum = html.escape(str(mc.get("summary", "")))
            ep_sum = html.escape(str(ep.get("summary", "")))
            resp_items = r.get("author_response") or []
            resp_html = ""
            if resp_items:
                lis = "".join(
                    f'<li><strong>{html.escape(str(x.get("issue_id", "")))}:</strong> {html.escape(str(x.get("action_taken", "")))}</li>'
                    for x in resp_items
                )
                resp_html = f'<ul class="study-author-resp">{lis}</ul>'
            audit_parts.append(
                f"<li><strong>Round {int(r.get('round', 1))} ({verdict_s}):</strong> "
                f"{mc_sum} {ep_sum}{resp_html}</li>"
            )
        audit_parts.append("</ol>")
    audit_parts.extend(["</div>", "</details>"])
    parts.append("\n".join(audit_parts))

    return "\n".join(parts)


def main() -> None:
    if CONTENT_DIR.exists():
        shutil.rmtree(CONTENT_DIR)
    if DATA_DIR.exists():
        shutil.rmtree(DATA_DIR)
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    app_cfg = json.loads((REPO_ROOT / "config.json").read_text(encoding="utf-8"))
    repo_url = str((app_cfg.get("sunday_study") or {}).get("repo_url", "https://github.com/jgarofoli/ai-2027-and-beyond"))

    base_path = _site_base_path()
    entry_links: Dict[str, Tuple[str, str]] = {}

    # Pre-load Sunday Studies so daily entries can carry automatic bidirectional links
    entries_root = REPO_ROOT / "entries"
    studies_dir = entries_root / "studies"
    sunday_studies: List[Dict[str, Any]] = []
    studies_by_target: Dict[str, List[Dict[str, str]]] = {}
    if studies_dir.exists():
        for md_path in sorted(studies_dir.glob("*.md")):
            parsed_s = book_prepare._parse_sunday_study_md(md_path)
            if parsed_s:
                sunday_studies.append(parsed_s)
                studies_by_target.setdefault(parsed_s["target_entry"], []).append({
                    "date": parsed_s["date"],
                    "title": parsed_s["title"],
                    "method_label": parsed_s["method_label"],
                    "verdict_direction": parsed_s["verdict_direction"],
                    "url": f"entries/{parsed_s['date']}-study/",
                })

    # 1. Load all calendar entries across all year folders (entries/2026/, entries/2027/, ...)
    calendar_entries: List[Dict[str, Any]] = []
    for year_dir in sorted(entries_root.iterdir()):
        if not year_dir.is_dir() or not re.fullmatch(r"\d{4}", year_dir.name):
            continue
        for md_path in sorted(year_dir.glob("*.md")):
            calendar_entries.append(book_prepare._parse_entry_md(md_path, is_bakeoff=False))

    for e in calendar_entries:
        entry_links[e["date"]] = (f"{base_path}/entries/{e['date']}/", e["title"])
        body_html = _render_body_html(e)
        hist_html = _render_inline_html(e["historical_note"])
        cal_html = _render_inline_html(e["calibration_note"])
        pm_html = _render_inline_html(e["premortem_note"])
        extra_html = _render_inline_html(e["extra_note"])
        fm = {
            "title": e["title"],
            "date": f"{e['date']}T06:00:00-08:00",
            "pub_day": e["date"],
            "slug": e["date"],
            "summary": e["summary"],
            "domains": [e["domain_slug"]] if e.get("domain_slug") else [],
            "domain_label": e["domain"],
            "dateline": e["dateline"],
            "short_date": e["short_date"],
            "day_of_year": e["day_of_year"],
            "is_essay": e["is_essay"],
            "has_math": "data-tex=" in (body_html + hist_html + cal_html + pm_html + extra_html),
            "length_mode": e["length_mode"],
            "word_count": e["word_count"],
            "model_label": e["model_label"],
            "fact_check_model_label": e["fact_check_model_label"],
            "pricer_model_label": e["pricer_model_label"],
            "models_attribution": e["models_attribution"],
            "authorship_label": "AI-generated",
            "fact_check": e["fact_check"],
            "forecast_claim": e["forecast_claim"],
            "forecast_horizon": e["forecast_horizon"],
            "forecast_odds_pct": e["forecast_odds_pct"],
            "echo_year": e["echo_year"],
            "echo_place": e["echo_place"],
            "echo_subject": e["echo_subject"],
            "echo_relation": e["echo_relation"],
            "sources": e["sources"],
            "historical_note": hist_html,
            "calibration_note": cal_html,
            "premortem_label": e["premortem_label"],
            "premortem_note": pm_html,
            "extra_note": extra_html,
            "related_studies": studies_by_target.get(e["date"], []),
            "in_main_feed": True,
        }
        _write_hugo_page(CONTENT_DIR / "entries" / f"{e['date']}.md", fm, body_html)

    # Section index for /entries/
    _write_hugo_page(
        CONTENT_DIR / "entries" / "_index.md",
        {"title": "Daily Chronicle", "description": "Chronological archive of daily entries, Sunday studies, monthly essays, and pipeline updates."},
        "",
    )

    # 2. Load Calibration Chapter ("Ten Dispatches" + Closing Essay) into /calibration/ (kept out of main RSS)
    cal_dir = entries_root / "2026-bakeoff"
    cal_entries: List[Dict[str, Any]] = []
    if cal_dir.exists():
        for md_path in sorted(
            p for p in cal_dir.glob("*.md") if p.name not in {"essay.md", "synthesis.md"}
        ):
            cal_entries.append(book_prepare._parse_entry_md(md_path, is_bakeoff=True))

        for idx, e in enumerate(cal_entries, start=1):
            entry_links[e["date"]] = (f"{base_path}/calibration/dispatch-{idx:02d}/", e["title"])
            body_html = _render_body_html(e)
            fm = {
                "title": e["title"],
                "date": f"2026-12-23T00:{idx:02d}:00-08:00",
                "pub_day": "2026-12-23",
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
                "models_attribution": e["models_attribution"],
                "authorship_label": "AI-generated",
                "fact_check": e["fact_check"],
                "forecast_claim": e["forecast_claim"],
                "forecast_horizon": e["forecast_horizon"],
                "forecast_odds_pct": e["forecast_odds_pct"],
                "sources": e["sources"],
                "historical_note": e["historical_note"],
                "calibration_note": e["calibration_note"],
                "premortem_label": e["premortem_label"],
                "premortem_note": e["premortem_note"],
                "extra_note": e["extra_note"],
                "in_main_feed": False,
            }
            _write_hugo_page(CONTENT_DIR / "calibration" / f"dispatch-{idx:02d}.md", fm, body_html)

        cal_essay_path = cal_dir / "essay.md"
        if not cal_essay_path.exists():
            cal_essay_path = cal_dir / "synthesis.md"
        if cal_essay_path.exists():
            import yaml
            sraw = cal_essay_path.read_text(encoding="utf-8")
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
                    CONTENT_DIR / "calibration" / "essay.md",
                    {
                        "title": book_prepare._smart_quotes(str(sfm.get("title", "Closing Essay"))),
                        "date": "2026-12-23T00:30:00-08:00",
                        "pub_day": "2026-12-23",
                        "weight": 99,
                        "slug": "essay",
                        "aliases": ["/calibration/synthesis/"],
                        "dateline": book_prepare._smart_quotes(str(sfm.get("subtitle", "Closing Essay · Ten Dispatches"))),
                        "short_date": "Closing essay",
                        "summary": book_prepare._smart_quotes(
                            str(
                                sfm.get(
                                    "summary",
                                    "Closed-book essay across the Ten Dispatches.",
                                )
                            )
                        ),
                        "is_calibration": True,
                        "is_monthly_essay": True,
                        "model_label": str(sfm.get("model_label", "")),
                        "models_attribution": _format_monthly_attribution(sfm),
                        "authorship_label": "AI-generated",
                        "in_main_feed": False,
                    },
                    "\n".join(paras),
                )

        _write_hugo_page(
            CONTENT_DIR / "calibration" / "_index.md",
            {
                "title": "Calibration: Ten Dispatches",
                "description": "Ten continuous-essay dispatches drafted during the December 2026 calibration experiment, independently cross-model fact-checked, and closed with a closed-book essay.",
            },
            "",
        )

    # 2b. Load Monthly Essay posts from entries/essays/YYYY-MM[-2].md (and legacy entries/syntheses/) into /entries/
    monthly_files: List[Path] = []
    for folder in ("essays", "syntheses"):
        d = entries_root / folder
        if d.exists():
            monthly_files.extend(sorted(d.glob("*.md")))

    monthly_count = 0
    if monthly_files:
        import yaml
        for md_path in monthly_files:
            sraw = md_path.read_text(encoding="utf-8")
            sm = re.match(r"^---\n(.*?)\n---\n(.*)$", sraw, re.DOTALL)
            if not sm:
                continue
            sfm = yaml.safe_load(sm.group(1)) or {}
            sbody = sm.group(2).strip()
            stem_m = re.match(r"^(\d{4}-\d{2})(?:-(\d+))?$", md_path.stem)
            ym = str(sfm.get("month", stem_m.group(1) if stem_m else md_path.stem)).strip()
            essay_idx = int(sfm.get("essay_index", int(stem_m.group(2)) if (stem_m and stem_m.group(2)) else 1))
            pub_date = str(sfm.get("date", f"{ym}-28")).strip()
            slug = f"{ym}-essay" if essay_idx == 1 else f"{ym}-essay-{essay_idx}"
            minute_offset = max(0, min(55, (essay_idx - 1) * 5))
            paras = [
                f"<p>{_render_linked_html(p.strip(), entry_links)}</p>"
                for p in re.split(r"\n\s*\n", sbody)
                if p.strip()
            ]
            body_joined = "\n".join(paras)
            page_fm: Dict[str, Any] = {
                "title": book_prepare._smart_quotes(str(sfm.get("title", f"{ym} Monthly Essay"))),
                "date": f"{pub_date}T18:{minute_offset:02d}:00-08:00",
                "pub_day": pub_date,
                "slug": slug,
                "dateline": book_prepare._smart_quotes(str(sfm.get("dateline", f"{ym} · Monthly Essay"))),
                "short_date": book_prepare._smart_quotes(str(sfm.get("short_date", f"{ym} essay"))),
                "domain_label": "Monthly Essay",
                "summary": book_prepare._smart_quotes(str(sfm.get("summary", ""))),
                "is_monthly_essay": True,
                "has_math": "data-tex=" in body_joined,
                "model_label": str(sfm.get("model_label", "")),
                "models_attribution": _format_monthly_attribution(sfm),
                "authorship_label": "AI-generated",
                "in_main_feed": True,
            }
            if essay_idx == 1:
                page_fm["aliases"] = [f"/entries/{ym}-synthesis/"]
            _write_hugo_page(
                CONTENT_DIR / "entries" / f"{slug}.md",
                page_fm,
                body_joined,
            )
            monthly_count += 1

    # 2c. Load pipeline / model / editorial update posts from entries/updates/*.md into /entries/
    updates_dir = entries_root / "updates"
    update_records: List[Dict[str, Any]] = []
    if updates_dir.exists():
        import yaml
        for md_path in sorted(updates_dir.glob("*.md")):
            uraw = md_path.read_text(encoding="utf-8")
            um = re.match(r"^---\n(.*?)\n---\n(.*)$", uraw, re.DOTALL)
            if not um:
                continue
            ufm = yaml.safe_load(um.group(1)) or {}
            ubody = um.group(2).strip()
            pub_date = str(ufm.get("date", "")).strip()
            if not pub_date:
                dm = re.match(r"^(\d{4}-\d{2}-\d{2})", md_path.stem)
                pub_date = dm.group(1) if dm else "2027-01-01"
            d_obj = dt.date.fromisoformat(pub_date)
            dateline = book_prepare._smart_quotes(str(ufm.get("dateline", d_obj.strftime("%a, %b %-d, %Y"))))
            short_date = book_prepare._smart_quotes(str(ufm.get("short_date", d_obj.strftime("%b %-d %a"))))
            slug = str(ufm.get("slug", md_path.stem)).strip()
            kind = str(ufm.get("kind", "pipeline")).strip().lower()
            kind_label = UPDATE_KIND_LABELS.get(kind, "Pipeline Update")
            effective_from = str(ufm.get("effective_from", "")).strip()
            authored_by = str(ufm.get("authored_by", "ai-assisted")).strip().lower()
            author_model_label = str(ufm.get("author_model_label", "")).strip()
            authorship_label = "Editor’s Note" if authored_by == "human" else "AI-drafted update"
            changes = ufm.get("changes") or []
            title = book_prepare._smart_quotes(str(ufm.get("title", slug)))
            summary = book_prepare._smart_quotes(str(ufm.get("summary", "")))
            pub_time = str(ufm.get("pub_time", "12:00:00-08:00")).strip()

            body_html = _render_update_body_html(ubody, changes, effective_from, entry_links, base_path=base_path)
            fm = {
                "title": title,
                "date": f"{pub_date}T{pub_time}",
                "pub_day": pub_date,
                "slug": slug,
                "dateline": dateline,
                "short_date": short_date,
                "domain_label": kind_label,
                "summary": summary,
                "is_update": True,
                "update_kind": kind,
                "significance": str(ufm.get("significance", "minor")).strip(),
                "effective_from": effective_from,
                "authored_by": authored_by,
                "authorship_label": authorship_label,
                "author_model_label": author_model_label,
                "changes": changes,
                "in_main_feed": True,
            }
            _write_hugo_page(CONTENT_DIR / "entries" / f"{slug}.md", fm, body_html)
            update_records.append({
                "date": pub_date,
                "short_date": short_date,
                "effective_from": effective_from or pub_date,
                "title": title,
                "kind": kind,
                "kind_label": kind_label,
                "summary": summary,
                "url": f"entries/{slug}/",
                "changes": changes,
            })

    # 2d. Emit Sunday Studies from entries/studies/*.md into /entries/ and build /studies/ index
    studies_index_rows: List[Dict[str, Any]] = []
    for s in sunday_studies:
        slug = f"{s['date']}-study"
        body_html = _render_study_body_html(s, entry_links, repo_url=repo_url)
        peer_review_html = _render_runs_html(s["peer_review_note_runs"]) if s.get("peer_review_note_runs") else _render_inline_html(s["peer_review_note"])
        caveats_html = _render_runs_html(s["model_caveats_runs"]) if s.get("model_caveats_runs") else _render_inline_html(s["model_caveats"])
        fm = {
            "title": s["title"],
            "date": f"{s['date']}T14:00:00-08:00",
            "pub_day": s["date"],
            "slug": slug,
            "dateline": f"{s['dateline']} · Sunday Study",
            "short_date": f"{s['short_date']} study",
            "domain_label": "Sunday Study",
            "domains": [s["domain_slug"]] if s.get("domain_slug") else [],
            "summary": s["summary"],
            "is_sunday_study": True,
            "has_math": "data-tex=" in (body_html + peer_review_html + caveats_html),
            "target_entry": s["target_entry"],
            "target_title": s["target_title"],
            "method_label": s["method_label"],
            "verdict_direction": s["verdict_direction"],
            "model_label": s["model_label"],
            "models_attribution": s["models_attribution"],
            "authorship_label": "AI-generated",
            "fact_check": s["peer_review"],
            "peer_review": s["peer_review"],
            "peer_review_rounds": s["peer_review_rounds"],
            "peer_review_note": peer_review_html,
            "model_caveats": caveats_html,
            "sources": s["sources"],
            "in_main_feed": True,
        }
        _write_hugo_page(CONTENT_DIR / "entries" / f"{slug}.md", fm, body_html)
        target_href = f"entries/{s['target_entry']}/" if s["target_entry"] in entry_links else ""
        studies_index_rows.append({
            "date": s["date"],
            "short_date": s["short_date"],
            "title": s["title"],
            "summary": s["summary"],
            "url": f"entries/{slug}/",
            "target_entry": s["target_entry"],
            "target_title": s["target_title"],
            "target_url": target_href,
            "method_label": s["method_label"],
            "verdict_direction": s["verdict_direction"],
            "peer_review": s["peer_review"],
            "peer_review_rounds": s["peer_review_rounds"],
        })

    # 3. Standalone utility pages: /about/, /forecasts/, /studies/, and /sources/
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
        CONTENT_DIR / "studies.md",
        {"title": "Sunday Studies", "layout": "studies", "url": "/studies/"},
        "",
    )
    _write_hugo_page(
        CONTENT_DIR / "sources.md",
        {"title": "Directory of Sources", "layout": "sources", "url": "/sources/"},
        "",
    )

    # 4. Data files for /sources/, /forecasts/, /studies/, and /about/
    all_entries = calendar_entries + cal_entries
    sources_dir = book_prepare._build_sources_directory(all_entries + sunday_studies)
    (DATA_DIR / "sources.json").write_text(json.dumps(sources_dir, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "studies.json").write_text(
        json.dumps(list(reversed(studies_index_rows)), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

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

    pipeline_data = {
        "current_stack": _build_current_stack(calendar_entries),
        "updates": list(reversed(update_records)),
    }
    (DATA_DIR / "pipeline.json").write_text(json.dumps(pipeline_data, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"Prepared Hugo site: {len(calendar_entries)} daily entries, "
        f"{len(sunday_studies)} Sunday studies, {monthly_count} monthly essays, "
        f"{len(update_records)} updates, {len(cal_entries)} calibration dispatches, "
        f"{len(sources_dir)} sources."
    )


if __name__ == "__main__":
    main()
