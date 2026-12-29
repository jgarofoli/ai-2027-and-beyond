#!/usr/bin/env python3
"""Daily 3-part page + endnotes email sender via Resend (stdlib Python, patterned on adgency)."""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import logging
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "book") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "book"))
import math_utils

RESEND_URL = "https://api.resend.com/emails"
log = logging.getLogger("ai2027.notify")


def load_config() -> Dict[str, Any]:
    with (REPO_ROOT / "config.json").open("r", encoding="utf-8") as fh:
        return json.load(fh)


INLINE_ITALIC_RE = re.compile(
    r"(?<![A-Za-z0-9_*])\*([^\s*](?:[^*\n]*?[^\s*])?)\*(?![A-Za-z0-9_*])"
)


def _render_inline_html(text: str) -> str:
    """Escape prose for HTML and render safe inline *italic* and LaTeX math spans."""
    if not text:
        return ""
    parts: List[str] = []
    for tok in math_utils.split_math_tokens(text):
        if tok["type"] == "math":
            parts.append(
                f'<span style="white-space:nowrap;">{math_utils.latex_to_html_fallback(tok["tex"])}</span>'
            )
            continue
        if tok["type"] == "display_math":
            parts.append(
                f'<div style="text-align:center;margin:0.75em 0;">{math_utils.latex_to_html_fallback(tok["tex"])}</div>'
            )
            continue
        chunk = tok["text"]
        pos = 0
        for m in INLINE_ITALIC_RE.finditer(chunk):
            if m.start() > pos:
                parts.append(html.escape(chunk[pos:m.start()]))
            parts.append(f"<em>{html.escape(m.group(1))}</em>")
            pos = m.end()
        if pos < len(chunk):
            parts.append(html.escape(chunk[pos:]))
    return "".join(parts).replace("\n", "<br>")


def _render_plain_math(text: str) -> str:
    """Replace LaTeX math spans with clean Unicode for plain-text emails."""
    if not text:
        return ""
    parts: List[str] = []
    for tok in math_utils.split_math_tokens(text):
        if tok["type"] in {"math", "display_math"}:
            parts.append(math_utils.latex_to_unicode(tok["tex"]))
        else:
            parts.append(tok["text"])
    return "".join(parts)


def _inject_gloss_html(text: str, term: str) -> tuple[str, bool]:
    """Escape text for HTML, render inline *italics*, and append <sup>*</sup> after first match of term."""
    if not term:
        return _render_inline_html(text), False
    m = re.search(re.escape(term), text, re.IGNORECASE)
    if not m:
        return _render_inline_html(text), False
    before = _render_inline_html(text[:m.start()])
    matched = html.escape(m.group(0))
    after = _render_inline_html(text[m.end():])
    return f'{before}{matched}<sup style="font-size:0.72em;color:#6b6860;">*</sup>{after}', True


def _inject_gloss_text(text: str, term: str) -> tuple[str, bool]:
    if not term:
        return text, False
    m = re.search(re.escape(term), text, re.IGNORECASE)
    if not m:
        return text, False
    return f"{text[:m.end()]}*{text[m.end():]}", True


def _escape_paragraphs(text: str, gloss_term: str = "") -> tuple[str, bool]:
    paras = [p.strip() for p in text.strip().split("\n\n") if p.strip()]
    out = []
    marked = False
    for p in paras:
        if gloss_term and not marked:
            rendered, hit = _inject_gloss_html(p, gloss_term)
            if hit:
                marked = True
        else:
            rendered = _render_inline_html(p)
        out.append(f'<p style="margin:0 0 0.95em 0;">{rendered}</p>')
    return "\n".join(out), marked


def _format_human_date(iso_date: str) -> str:
    d = dt.date.fromisoformat(iso_date)
    return d.strftime("%A, %B %-d, %Y")


def render_html(iso_date: str, entry: Dict[str, Any], cfg: Dict[str, Any], model_label: str = "") -> str:
    human_date = _format_human_date(iso_date)
    title = str(entry.get("title", ""))

    present = entry["present"]
    future = entry["future"]
    gloss = entry.get("gloss") or {}
    gloss_term = str(gloss.get("term", "")).strip()
    gloss_note = str(gloss.get("note", "")).strip()
    endnotes = entry["endnotes"]
    future_meta = f"{future['horizon']} · {future['odds_pct']}%"
    is_essay = bool(str(entry.get("essay", "")).strip())

    summary = str(entry.get("summary", "")).strip()
    parts = [
        '<div style="font-family:Georgia,\'Times New Roman\',serif;font-size:16px;line-height:1.62;color:#1c1c1a;max-width:600px;margin:0 auto;">',
        f'<div style="color:#6b6860;margin-bottom:4px;">{html.escape(human_date)}</div>',
        f'<h1 style="font-size:16px;line-height:1.4;font-weight:bold;margin:0 0 6px 0;color:#111;">{html.escape(title)}</h1>',
        (
            f'<div style="font-style:italic;font-size:15px;line-height:1.48;color:#5d5a52;margin:0 0 12px 0;">{_render_inline_html(summary)}</div>'
            if summary
            else ""
        ),
        '<hr style="border:none;border-top:1px solid #d4d0c8;margin:0 0 18px 0;">',
    ]

    if is_essay:
        essay_html, marked = _escape_paragraphs(str(entry["essay"]), gloss_term)
        claim_html, _ = _inject_gloss_html(future["claim"], "" if marked else gloss_term)
        ripple_raw = str(future.get("ripple", "")).strip()
        ripple_html = (
            f'<div style="margin-top:8px;padding-top:7px;border-top:1px solid #e6e3dc;font-size:14.5px;line-height:1.5;color:#4a4842;">'
            f'<span style="font-style:normal;font-weight:bold;color:#6b6860;">Further out:</span> '
            f'{_render_inline_html(ripple_raw)}</div>'
            if ripple_raw
            else ""
        )
        parts.extend([
            essay_html,
            f'<div style="margin:18px 0 4px 0;padding:10px 14px;border-left:2px solid #8a867c;background:#f8f7f4;">'
            f'<div style="color:#6b6860;margin-bottom:4px;">'
            f'<strong>Forecast</strong> &middot; {html.escape(future_meta)}</div>'
            f'<div style="font-style:italic;color:#2b2a26;">{claim_html}</div>'
            f'{ripple_html}'
            f'</div>',
        ])
    else:
        past = entry["past"]
        present_html, marked = _escape_paragraphs(present["text"], gloss_term)
        past_html, hit = _escape_paragraphs(past["text"], "" if marked else gloss_term)
        marked = marked or hit
        claim_html, hit = _inject_gloss_html(future["claim"], "" if marked else gloss_term)
        marked = marked or hit
        future_html, _ = _escape_paragraphs(future["text"], "" if marked else gloss_term)
        dinkus = (
            '<div style="text-align:center;letter-spacing:0.45em;color:#8a867c;'
            'margin:16px 0 14px 0;">* * *</div>'
        )
        parts.extend([
            present_html,
            dinkus,
            past_html,
            dinkus,
            f'<p style="margin:0 0 0.8em 0;padding-left:12px;border-left:2px solid #d4d0c8;font-style:italic;color:#2b2a26;">'
            f'{claim_html} '
            f'<span style="font-style:normal;color:#6b6860;">({html.escape(future_meta)})</span></p>',
            future_html,
        ])
    if gloss_term and gloss_note:
        parts.append(
            '<p style="margin:14px 0 0 0;padding-top:8px;border-top:1px solid #eceae4;'
            'color:#6b6860;">'
            f'<sup>*</sup> <em>{html.escape(gloss_term)}:</em> '
            f'{html.escape(gloss_note)}</p>'
        )
    parts.extend([
        # Endnotes
        '<hr style="border:none;border-top:1px solid #e2dfd8;margin:26px 0 16px 0;">',
        '<div style="color:#55524b;">',
        '<div style="color:#6b6860;margin:0 0 8px 0;">'
        '<strong>Notes &amp; Sources</strong>'
        + (f' <span style="font-style:italic;color:#8a867c;">&middot; {html.escape(model_label)}</span>' if model_label else '')
        + '</div>',
        '<ol style="padding-left:1.3em;margin:0 0 12px 0;">',
    ])

    for src in present.get("sources", []):
        stitle = html.escape(str(src["title"]))
        outlet = html.escape(str(src["outlet"]))
        sdate = html.escape(str(src["date"]))
        url = html.escape(str(src["url"]))
        note = html.escape(str(src.get("note", "")).strip())
        note_html = (
            f'<div style="font-style:italic;color:#6b6860;margin-top:2px;">{note}</div>'
            if note
            else ""
        )
        parts.append(
            f'<li style="margin-bottom:8px;">{outlet}, &ldquo;<a href="{url}" style="color:#7a4b2a;">{stitle}</a>,&rdquo; {sdate}.{note_html}</li>'
        )
    parts.append("</ol>")

    if endnotes.get("historical_note"):
        parts.append(
            f'<p style="margin:0 0 8px 0;"><strong>Historical note:</strong> {_render_inline_html(endnotes["historical_note"])}</p>'
        )
    if endnotes.get("calibration_note"):
        parts.append(
            f'<p style="margin:0 0 8px 0;"><strong>Calibration:</strong> {_render_inline_html(endnotes["calibration_note"])}</p>'
        )
    if endnotes.get("premortem_note"):
        pm_label = str(endnotes.get("premortem_label") or "Premortem").strip()
        parts.append(
            f'<p style="margin:0 0 8px 0;"><strong>{html.escape(pm_label)}:</strong> {_render_inline_html(endnotes["premortem_note"])}</p>'
        )
    if endnotes.get("extra_note"):
        parts.append(
            f'<p style="margin:0 0 8px 0;"><strong>Aside:</strong> {_render_inline_html(endnotes["extra_note"])}</p>'
        )

    parts.append("</div></div>")
    return "\n".join(parts)


def render_text(iso_date: str, entry: Dict[str, Any], cfg: Dict[str, Any], model_label: str = "") -> str:
    human_date = _format_human_date(iso_date)
    present = entry["present"]
    future = entry["future"]
    gloss = entry.get("gloss") or {}
    gloss_term = str(gloss.get("term", "")).strip()
    gloss_note = str(gloss.get("note", "")).strip()
    endnotes = entry["endnotes"]
    is_essay = bool(str(entry.get("essay", "")).strip())

    lines: List[str] = [
        human_date,
        entry["title"],
        "=" * min(len(entry["title"]), 64),
        "",
    ]

    if is_essay:
        e_text, marked = _inject_gloss_text(str(entry["essay"]).strip(), gloss_term)
        c_text, _ = _inject_gloss_text(future["claim"].strip(), "" if marked else gloss_term)
        lines.extend([
            e_text,
            "",
            f"FORECAST ({future['horizon']} · {future['odds_pct']}%): {c_text}",
        ])
        ripple_raw = str(future.get("ripple", "")).strip()
        if ripple_raw:
            lines.append(f"FURTHER OUT: {ripple_raw}")
    else:
        past = entry["past"]
        p_text, marked = _inject_gloss_text(present["text"].strip(), gloss_term)
        pa_text, hit = _inject_gloss_text(past["text"].strip(), "" if marked else gloss_term)
        marked = marked or hit
        c_text, hit = _inject_gloss_text(future["claim"].strip(), "" if marked else gloss_term)
        marked = marked or hit
        f_text, _ = _inject_gloss_text(future["text"].strip(), "" if marked else gloss_term)
        lines.extend([
            p_text,
            "",
            "* * *",
            "",
            pa_text,
            "",
            "* * *",
            "",
            f"{c_text} ({future['horizon']} · {future['odds_pct']}%)",
            "",
            f_text,
        ])
    if gloss_term and gloss_note:
        lines.extend(["", f"* {gloss_term}: {gloss_note}"])
    lines.extend([
        "",
        "---",
        "NOTES & SOURCES" + (f" · {model_label}" if model_label else ""),
    ])
    for i, src in enumerate(present.get("sources", []), start=1):
        lines.append(f"{i}. {src['outlet']}, \"{src['title']},\" {src['date']}.")
        note = str(src.get("note", "")).strip()
        if note:
            lines.append(f"   {note}")
        lines.append(f"   {src['url']}")
    if endnotes.get("historical_note"):
        lines.append(f"\nHistorical note: {endnotes['historical_note'].strip()}")
    if endnotes.get("calibration_note"):
        lines.append(f"\nCalibration: {endnotes['calibration_note'].strip()}")
    if endnotes.get("premortem_note"):
        pm_label = str(endnotes.get("premortem_label") or "Premortem").strip()
        lines.append(f"\n{pm_label}: {endnotes['premortem_note'].strip()}")
    if endnotes.get("extra_note"):
        lines.append(f"\nAside: {endnotes['extra_note'].strip()}")
    return "\n".join(lines) + "\n"


def send_daily_email(
    iso_date: str,
    entry: Dict[str, Any],
    cfg: Optional[Dict[str, Any]] = None,
    model_label: str = "",
) -> bool:
    cfg = cfg or load_config()
    ecfg = cfg.get("email", {})
    if not ecfg.get("enabled", True):
        log.info("Email disabled in config.json; skipping send.")
        return False

    key = os.environ.get("RESEND_API_KEY")
    to = ecfg.get("to") or []
    if not key:
        log.warning("RESEND_API_KEY not set in environment; skipping email.")
        return False
    if not to:
        log.warning("No recipients configured in config.json; skipping email.")
        return False

    sender = os.environ.get("RESEND_FROM") or ecfg.get("from") or "ai-2027 <onboarding@resend.dev>"
    prefix = ecfg.get("subject_prefix", "[ai-2027]").strip()
    d = dt.date.fromisoformat(iso_date)
    short_date = d.strftime("%b %-d")
    subject = f"{prefix} {short_date} — {entry['title']}"

    msg = {
        "from": sender,
        "to": to,
        "subject": subject,
        "text": render_text(iso_date, entry, cfg, model_label=model_label),
        "html": render_html(iso_date, entry, cfg, model_label=model_label),
    }
    payload = json.dumps(msg).encode("utf-8")
    req = urllib.request.Request(
        RESEND_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "ai-2027-and-beyond/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            ok = 200 <= resp.status < 300
            log.info("Resend HTTP %s for %r to %s", resp.status, subject, to)
            return ok
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        log.error("Resend rejected send: HTTP %s -- %s", exc.code, detail)
        return False
    except urllib.error.URLError as exc:
        log.error("Resend request failed: %s", exc.reason)
        return False


def send_alert_email(
    subject: str,
    body: str,
    cfg: Optional[Dict[str, Any]] = None,
) -> bool:
    """Send a short operational alert email (auth expiry, run failure) via Resend."""
    cfg = cfg or load_config()
    ecfg = cfg.get("email", {})
    if not ecfg.get("enabled", True):
        return False

    key = os.environ.get("RESEND_API_KEY")
    to = ecfg.get("to") or []
    if not key or not to:
        log.warning("Cannot send alert email (missing RESEND_API_KEY or recipients).")
        return False

    sender = os.environ.get("RESEND_FROM") or ecfg.get("from") or "ai-2027 <onboarding@resend.dev>"
    prefix = ecfg.get("subject_prefix", "[ai-2027]").strip()
    full_subject = subject if subject.startswith(prefix) else f"{prefix} {subject}"
    html_body = (
        '<div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;font-size:14px;'
        'line-height:1.55;color:#1c1c1a;max-width:600px;">'
        f'<pre style="white-space:pre-wrap;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;'
        f'font-size:13px;background:#f5f4f0;padding:12px 14px;border-radius:4px;">{html.escape(body)}</pre>'
        "</div>"
    )
    msg = {
        "from": sender,
        "to": to,
        "subject": full_subject,
        "text": body.strip() + "\n",
        "html": html_body,
    }
    payload = json.dumps(msg).encode("utf-8")
    req = urllib.request.Request(
        RESEND_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "ai-2027-and-beyond/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            ok = 200 <= resp.status < 300
            log.info("Resend alert HTTP %s for %r", resp.status, full_subject)
            return ok
    except Exception as exc:
        log.error("Failed to send alert email: %s", exc)
        return False


def _strip_entry_links(text: str) -> str:
    return re.sub(r"\[([^\]]+)\]\(entry:[A-Za-z0-9_-]+\)", r"\1", text)


def render_study_html(
    iso_date: str,
    study: Dict[str, Any],
    cfg: Dict[str, Any],
    models_attribution: str = "",
) -> str:
    human_date = _format_human_date(iso_date)
    ss_cfg = cfg.get("sunday_study", {})
    site_url = str(ss_cfg.get("site_url", "https://jgarofoli.github.io/ai-2027-and-beyond")).rstrip("/")
    repo_url = str(ss_cfg.get("repo_url", "https://github.com/jgarofoli/ai-2027-and-beyond")).rstrip("/")
    study_url = f"{site_url}/entries/{iso_date}-study/"
    target_url = f"{site_url}/entries/{study['target_entry']}/"
    code_url = f"{repo_url}/tree/main/meta/sunday-studies/{iso_date}"

    verdict = study.get("verdict") or {}
    v_dir = str(verdict.get("direction", "")).strip().upper()
    v_note = str(verdict.get("note", "")).strip()

    essay_clean = _strip_entry_links(str(study.get("essay", "")))
    essay_html, _ = _escape_paragraphs(essay_clean)

    study_summary = str(study.get("summary", "")).strip()
    rtbl = study.get("results_table")
    table_html = ""
    if isinstance(rtbl, dict) and rtbl.get("columns") and rtbl.get("rows"):
        t_rows = []
        ths = "".join(
            f'<th style="text-align:{"left" if idx == 0 else "right"};padding:6px 8px;border-bottom:1.5px solid #8a867c;font-size:12px;text-transform:uppercase;color:#6b6860;white-space:nowrap;">{_render_inline_html(str(c))}</th>'
            for idx, c in enumerate(rtbl["columns"])
        )
        for row in rtbl["rows"]:
            tds = "".join(
                f'<td style="text-align:{"left" if idx == 0 else "right"};padding:6px 8px;border-bottom:1px solid #e2dfd8;font-size:14px;'
                + ('white-space:nowrap;font-variant-numeric:tabular-nums;">' if idx > 0 else '">')
                + (f'<strong>{_render_inline_html(str(cell))}</strong>' if idx == 0 else _render_inline_html(str(cell)))
                + "</td>"
                for idx, cell in enumerate(row)
            )
            t_rows.append(f"<tr>{tds}</tr>")
        cap = (
            f'<div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;font-size:13px;font-weight:bold;color:#1c1c1a;margin-bottom:6px;">{_render_inline_html(str(rtbl.get("caption", "")))}</div>'
            if rtbl.get("caption")
            else ""
        )
        table_html = (
            f'<div style="margin:16px 0;overflow-x:auto;">{cap}'
            f'<table style="width:100%;border-collapse:collapse;"><thead><tr>{ths}</tr></thead>'
            f'<tbody>{"".join(t_rows)}</tbody></table></div>'
        )

    parts = [
        '<div style="font-family:Georgia,\'Times New Roman\',serif;font-size:16px;line-height:1.62;color:#1c1c1a;max-width:600px;margin:0 auto;">',
        f'<div style="color:#6b6860;margin-bottom:4px;">Sunday Study &middot; {html.escape(human_date)} &middot; {html.escape(str(study.get("method_label", "")))}</div>',
        f'<h1 style="font-size:16px;line-height:1.4;font-weight:bold;margin:0 0 6px 0;color:#111;">{html.escape(str(study.get("title", "")))}</h1>',
        (
            f'<div style="font-style:italic;font-size:15px;line-height:1.48;color:#5d5a52;margin:0 0 8px 0;">{_render_inline_html(study_summary)}</div>'
            if study_summary
            else ""
        ),
        f'<div style="font-size:14px;color:#6b6860;margin-bottom:14px;">Revisiting <a href="{html.escape(target_url)}" style="color:#7a4b2a;">{html.escape(str(study.get("target_entry", "")))}: {html.escape(str(study.get("target_title", "")))}</a></div>',
        '<hr style="border:none;border-top:1px solid #d4d0c8;margin:0 0 18px 0;">',
        f'<div style="margin:0 0 18px 0;padding:10px 14px;border-left:2px solid #7a4b2a;background:#f8f7f4;font-size:14px;">'
        f'<div style="color:#6b6860;margin-bottom:4px;"><strong>Method</strong> &middot; Seed {html.escape(str(study.get("seed", "")))}</div>'
        f'<div>{_render_inline_html(str(study.get("method_summary", "")))}</div>'
        f'</div>',
        essay_html,
        table_html,
        f'<div style="margin:18px 0 14px 0;padding:10px 14px;border-left:2px solid #8a867c;background:#f8f7f4;">'
        f'<div style="color:#6b6860;margin-bottom:4px;"><strong>Study Verdict</strong> &middot; {html.escape(v_dir)}</div>'
        f'<div style="font-style:italic;color:#2b2a26;">{_render_inline_html(v_note)}</div>'
        f'</div>',
        f'<p style="font-size:14px;color:#6b6860;">View the SVG figure, interactive parameter table, and peer-model review trace on the <a href="{html.escape(study_url)}" style="color:#7a4b2a;">site</a>, or inspect <code>model.py</code> and <code>peer-review.md</code> on <a href="{html.escape(code_url)}" style="color:#7a4b2a;">GitHub</a>.</p>',
        '<hr style="border:none;border-top:1px solid #e2dfd8;margin:22px 0 14px 0;">',
        '<div style="color:#55524b;font-size:14px;">',
        '<div style="color:#6b6860;margin:0 0 8px 0;"><strong>Notes, Peer-Model Review &amp; Reproducibility</strong>'
        + (f' <span style="font-style:italic;color:#8a867c;">&middot; {html.escape(models_attribution)}</span>' if models_attribution else "")
        + "</div>",
    ]
    if study.get("model_caveats"):
        parts.append(f'<p style="margin:0 0 8px 0;"><strong>Model caveats:</strong> {_render_inline_html(str(study["model_caveats"]))}</p>')
    if study.get("peer_review_note"):
        rounds = study.get("peer_review_rounds", 1)
        status = study.get("peer_review_status", "pass")
        parts.append(
            f'<p style="margin:0 0 8px 0;"><strong>Peer-model review ({rounds} {"round" if rounds == 1 else "rounds"} &middot; {html.escape(str(status))}):</strong> '
            f'{_render_inline_html(str(study["peer_review_note"]))}</p>'
        )
    parts.append("</div></div>")
    return "\n".join(parts)


def render_study_text(
    iso_date: str,
    study: Dict[str, Any],
    cfg: Dict[str, Any],
    models_attribution: str = "",
) -> str:
    human_date = _format_human_date(iso_date)
    ss_cfg = cfg.get("sunday_study", {})
    site_url = str(ss_cfg.get("site_url", "https://jgarofoli.github.io/ai-2027-and-beyond")).rstrip("/")
    repo_url = str(ss_cfg.get("repo_url", "https://github.com/jgarofoli/ai-2027-and-beyond")).rstrip("/")
    verdict = study.get("verdict") or {}

    lines = [
        f"SUNDAY STUDY · {human_date} · {study.get('method_label', '')}",
        str(study.get("title", "")),
        "=" * min(len(str(study.get("title", ""))), 64),
        f"Revisiting {study.get('target_entry', '')}: {study.get('target_title', '')}",
        "",
        f"METHOD (Seed {study.get('seed', '')}): {_render_plain_math(str(study.get('method_summary', '')))}",
        "",
        _render_plain_math(_strip_entry_links(str(study.get("essay", "")).strip())),
        "",
        f"STUDY VERDICT ({str(verdict.get('direction', '')).upper()}): {_render_plain_math(str(verdict.get('note', '')))}",
        "",
        f"Figure & trace: {site_url}/entries/{iso_date}-study/",
        f"Code & audit:   {repo_url}/tree/main/meta/sunday-studies/{iso_date}",
        "",
        "---",
        "NOTES & PEER-MODEL REVIEW" + (f" · {models_attribution}" if models_attribution else ""),
        f"Model caveats: {_render_plain_math(str(study.get('model_caveats', '')))}",
        f"Peer-model review ({study.get('peer_review_rounds', 1)} rounds · {study.get('peer_review_status', 'pass')}): {_render_plain_math(str(study.get('peer_review_note', '')))}",
    ]
    return "\n".join(lines) + "\n"


def send_sunday_study_email(
    iso_date: str,
    study: Dict[str, Any],
    cfg: Optional[Dict[str, Any]] = None,
    models_attribution: str = "",
) -> bool:
    cfg = cfg or load_config()
    ecfg = cfg.get("email", {})
    if not ecfg.get("enabled", True):
        log.info("Email disabled in config.json; skipping Sunday Study send.")
        return False

    key = os.environ.get("RESEND_API_KEY")
    to = ecfg.get("to") or []
    if not key or not to:
        log.warning("RESEND_API_KEY or recipients missing; skipping Sunday Study email.")
        return False

    sender = os.environ.get("RESEND_FROM") or ecfg.get("from") or "ai-2027 <onboarding@resend.dev>"
    prefix = ecfg.get("subject_prefix", "[ai-2027]").strip()
    d = dt.date.fromisoformat(iso_date)
    short_date = d.strftime("%b %-d")
    subject = f"{prefix} Sunday Study ({short_date}) — {study['title']}"

    msg = {
        "from": sender,
        "to": to,
        "subject": subject,
        "text": render_study_text(iso_date, study, cfg, models_attribution=models_attribution),
        "html": render_study_html(iso_date, study, cfg, models_attribution=models_attribution),
    }
    payload = json.dumps(msg).encode("utf-8")
    req = urllib.request.Request(
        RESEND_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "ai-2027-and-beyond/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            ok = 200 <= resp.status < 300
            log.info("Resend Sunday Study HTTP %s for %r to %s", resp.status, subject, to)
            return ok
    except Exception as exc:
        log.error("Resend Sunday Study send failed: %s", exc)
        return False



if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="Send a test email via Resend.")
    args = ap.parse_args()
    if args.test:
        sample = {
            "title": "Test Dispatch from Garage",
            "present": {
                "text": "This is a test dispatch verifying the Resend email pipe for ai-2027-and-beyond.",
                "sources": [{
                    "title": "Example Source",
                    "outlet": "Test",
                    "date": "2026-12-21",
                    "url": "https://example.com",
                    "note": "One-sentence summary of the specific fact drawn from this source.",
                }],
            },
            "past": {
                "text": "What hath God wrought — test paragraph two.",
            },
            "future": {
                "claim": "Daily emails will arrive reliably at 6:00 a.m. Pacific.",
                "horizon": "By Jan 2027",
                "odds_pct": 85,
                "text": "A systemd timer plus Resend makes daily delivery boring and dependable.",
            },
            "endnotes": {
                "historical_note": "Samuel Morse sent the first telegraph message on May 24, 1844.",
                "calibration_note": "Main failure mode: expired API key or network blip.",
                "extra_note": "",
            },
        }
        ok = send_daily_email(dt.date.today().isoformat(), sample)
        sys.exit(0 if ok else 1)
    ap.print_help()
