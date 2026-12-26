#!/usr/bin/env python3
"""Closed-book Monthly Essay generator for ai-2027-and-beyond.

Runs a three-step closed-book editorial desk over the target month's entries
(and, for 2026-12 only unless overridden, the ten calibration dispatches in
entries/2026-bakeoff/):
  1. Pitch Slate (agy): pitches 3 distinct, non-overlapping candidate essays,
     each anchored in 2-4 focal entries with one arguable thesis and internal
     friction from the month's file.
  2. Commissioning (claude Opus closed-book, no web tools): evaluates the slate
     against the corpus and prior Monthly Essays, always commissioning the
     single strongest pitch—and commissioning a second essay (hard cap: 2) only
     when >=18 entries are in scope and all four orthogonality/regret gates hold.
  3. Focused Drafting (agy, context-isolated to the commissioned focal entries):
     drafts a 700-900 word (hard bounds 640-960) Economist-register essay per
     commissioned brief, validates inline `[label](entry:<id>)` cross-references,
     writes entries/essays/YYYY-MM[-2].md and meta/monthly-essays/YYYY-MM.json,
     and optionally commits and pushes to git.

Usage:
  python3 runner/monthly.py --month 2026-12 --dry-run
  python3 runner/monthly.py --month 2026-12 --bakeoff-only --overwrite --no-commit
  python3 runner/monthly.py --month 2026-12 --no-commit
  python3 runner/monthly.py --month 2027-01
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "book"))

import prepare as book_prepare  # noqa: E402
from runner import daily  # noqa: E402
from runner.notify import load_config  # noqa: E402
from runner.standfirst import run_sub_editor  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("ai2027.monthly")

MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

ROMAN = {1: "I", 2: "II"}

PAREN_ENTRY_REF_RE = re.compile(r"\([^)\n]*\[[^\]]+\]\(entry:[A-Za-z0-9_-]+\)[^)\n]*\)")
STRUCTURAL_MD_RE = re.compile(r"^\s*(?:#{1,6}\s+|[-*+]\s+|\d+\.\s+)", re.MULTILINE)


def _pitch_slate_schema(min_candidates: int = 3, max_candidates: int = 3) -> Dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["candidates"],
        "properties": {
            "candidates": {
                "type": "array",
                "minItems": min_candidates,
                "maxItems": max_candidates,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "id",
                        "working_title",
                        "focal_entries",
                        "thesis",
                        "internal_friction",
                        "why_non_obvious",
                    ],
                    "properties": {
                        "id": {
                            "type": "string",
                            "enum": ["A", "B", "C"],
                            "description": "Distinct pitch identifier (A, B, C).",
                        },
                        "working_title": {
                            "type": "string",
                            "minLength": 12,
                            "maxLength": 110,
                            "description": "Plain, concrete, declarative sentence-case title stating the argument.",
                        },
                        "focal_entries": {
                            "type": "array",
                            "minItems": 2,
                            "maxItems": 4,
                            "items": {"type": "string"},
                            "description": "2-4 entry IDs from the month's file that anchor (and, where helpful, push back against) this argument.",
                        },
                        "thesis": {
                            "type": "string",
                            "minLength": 40,
                            "maxLength": 340,
                            "description": "1-2 sentences stating one specific, arguable claim.",
                        },
                        "internal_friction": {
                            "type": "string",
                            "minLength": 40,
                            "maxLength": 340,
                            "description": "1-2 sentences naming the sharpest resistance inside the file: a contrasting entry, a wide author-vs.-pricer split, or a developing capability shift.",
                        },
                        "why_non_obvious": {
                            "type": "string",
                            "minLength": 30,
                            "maxLength": 260,
                            "description": "One sentence on what holding these entries together reveals that no single daily entry already stated on its own.",
                        },
                    },
                },
            }
        },
    }


def _commission_schema(max_commissioned: int = 2) -> Dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["evaluations", "commissioned", "second_essay_decision"],
        "properties": {
            "evaluations": {
                "type": "array",
                "minItems": 1,
                "maxItems": 3,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id", "verdict", "critique"],
                    "properties": {
                        "id": {"type": "string"},
                        "verdict": {
                            "type": "string",
                            "enum": ["commission_primary", "commission_secondary", "pass"],
                        },
                        "critique": {
                            "type": "string",
                            "minLength": 20,
                            "maxLength": 380,
                            "description": "Concise evaluation of emergent leverage (1+1>2), internal resistance, concrete specificity, and novelty vs. prior Monthly Essays.",
                        },
                    },
                },
            },
            "commissioned": {
                "type": "array",
                "minItems": 1,
                "maxItems": max_commissioned,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "pitch_id",
                        "focal_entries",
                        "commissioned_thesis",
                        "editorial_guidance",
                    ],
                    "properties": {
                        "pitch_id": {"type": "string"},
                        "focal_entries": {
                            "type": "array",
                            "minItems": 2,
                            "maxItems": 4,
                            "items": {"type": "string"},
                            "description": "Locked set of 2-4 valid entry IDs the writer must examine and cite.",
                        },
                        "commissioned_thesis": {
                            "type": "string",
                            "minLength": 35,
                            "maxLength": 360,
                            "description": "Refined 1-2 sentence thesis statement for the commissioned essay.",
                        },
                        "editorial_guidance": {
                            "type": "string",
                            "minLength": 35,
                            "maxLength": 460,
                            "description": "1-3 sentences instructing the writer on the exact mechanism to unpack, the counter-pressure or capability shift to test seriously, and clichés to avoid.",
                        },
                    },
                },
            },
            "second_essay_decision": {
                "type": "string",
                "minLength": 20,
                "maxLength": 340,
                "description": "Why a second essay was declined (the ~80% norm) or why all four hard-gate criteria were satisfied.",
            },
        },
    }


ESSAY_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "summary", "essay"],
    "properties": {
        "title": {
            "type": "string",
            "minLength": 12,
            "maxLength": 110,
            "description": "Plain, concrete, declarative sentence-case title stating the essay's central claim (no puns or magazine slogans).",
        },
        "summary": {
            "type": "string",
            "minLength": 30,
            "maxLength": 200,
            "description": "Working standfirst (one crisp plain-English sentence, <=195 chars) stating the 'so what' without repeating the headline; polished by the Sub-Editor after drafting.",
        },
        "essay": {
            "type": "string",
            "minLength": 2400,
            "description": "5-7 continuous paragraphs of unhurried closed-book argument with inline [label](entry:<id>) links to the commissioned focal entries.",
        },
    },
}


def _dedupe_preserve_order(items: List[str]) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for raw in items:
        s = str(raw).strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _collect_entries(
    ym: str,
    include_calibration: bool,
    bakeoff_only: bool = False,
) -> List[Dict[str, Any]]:
    year_s, _ = ym.split("-")
    entries: List[Dict[str, Any]] = []
    if not bakeoff_only:
        year_dir = REPO_ROOT / "entries" / year_s
        if year_dir.exists():
            for md_path in sorted(year_dir.glob(f"{ym}-*.md")):
                entries.append(book_prepare._parse_entry_md(md_path, is_bakeoff=False))

    if include_calibration or bakeoff_only:
        cal_dir = REPO_ROOT / "entries" / f"{year_s}-bakeoff"
        if cal_dir.exists():
            for md_path in sorted(
                p for p in cal_dir.glob("*.md") if p.name not in {"essay.md", "synthesis.md"}
            ):
                entries.append(book_prepare._parse_entry_md(md_path, is_bakeoff=True))

    return entries


def _lookup_pricer_premortem(e: Dict[str, Any]) -> Tuple[Any, str]:
    """Return (base_rate_pct, premortem) from entry endnotes or meta/fact-checks/<date>.json."""
    base_rate = e.get("forecast_base_rate_pricer")
    note = str(e.get("premortem_note", "")).strip()
    if note:
        return base_rate, note
    fc_path = REPO_ROOT / "meta" / "fact-checks" / f"{e['date']}.json"
    if fc_path.exists():
        try:
            audit = json.loads(fc_path.read_text(encoding="utf-8"))
            fp = audit.get("forecast_pricing") or {}
            if base_rate is None and isinstance(fp.get("base_rate_pct"), int):
                base_rate = fp["base_rate_pct"]
            pm = " ".join(str(fp.get("premortem", "")).strip().split())
            if pm:
                return base_rate, pm
        except Exception:
            pass
    return base_rate, ""


def _load_prior_essays(ym: str, max_prior: int = 6) -> str:
    """Load a compact digest of prior months' Monthly Essays so theses compound rather than repeat."""
    import yaml

    candidate_files: List[Path] = []
    for folder in ("essays", "syntheses"):
        d = REPO_ROOT / "entries" / folder
        if d.exists():
            for p in sorted(d.glob("*.md")):
                m = re.match(r"^(\d{4}-\d{2})(?:-\d+)?$", p.stem)
                file_ym = m.group(1) if m else p.stem[:7]
                if file_ym < ym:
                    candidate_files.append(p)

    if not candidate_files:
        return ""

    blocks: List[str] = []
    for p in sorted(candidate_files, key=lambda x: x.stem)[-max_prior:]:
        raw = p.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.DOTALL)
        if not m:
            continue
        fm = yaml.safe_load(m.group(1)) or {}
        body = m.group(2).strip()
        paras = [
            book_prepare._strip_entry_links(pr.strip())
            for pr in re.split(r"\n\s*\n", body)
            if pr.strip()
        ]
        closing = paras[-1] if paras else ""
        title = str(fm.get("title", p.stem)).strip()
        summary = str(fm.get("summary", "")).strip()
        focal = fm.get("focal_entries") or []
        focal_str = f" [focal entries: {', '.join(str(x) for x in focal)}]" if focal else ""
        blocks.append(
            f"- {p.stem}{focal_str} — \"{title}\": {summary}\n"
            + (f"  Closing claim & hinge: {closing}" if closing else "")
        )
    return "\n".join(blocks)


def _format_entry_for_prompt(e: Dict[str, Any]) -> str:
    if e["is_essay"]:
        body = "\n\n".join(e["essay_paras"])
    else:
        body = "\n\n".join(e["present_paras"] + e["past_paras"] + e["future_paras"])
    odds_str = f"{e['forecast_odds_pct']}%"
    author_o = e.get("forecast_odds_author")
    pricer_o = e.get("forecast_odds_pricer")
    premortem_line = ""
    if author_o is not None and pricer_o is not None:
        base_rate, pm_text = _lookup_pricer_premortem(e)
        br_str = f", base rate {base_rate}%" if isinstance(base_rate, int) else ""
        odds_str += f" [author {author_o}% / blind pricer {pricer_o}%{br_str}]"
        if pm_text and abs(author_o - pricer_o) >= 8:
            premortem_line = f"Blind-pricer premortem: {pm_text}\n"
    return (
        f"=== ENTRY ID: {e['date']} ({e['dateline']} · {e['domain']}) ===\n"
        f"Title: {e['title']}\n"
        f"Historical anchor: {e['echo_year']} ({e['echo_place']}) — {e['echo_subject']} [relation: {e['echo_relation']}]\n"
        f"Forecast ({e['forecast_horizon']}, {odds_str}): {e['forecast_claim']}\n"
        f"{premortem_line}\n"
        f"{body}\n"
    )


def _scope_labels(ym: str, entries: List[Dict[str, Any]], include_calibration: bool, bakeoff_only: bool) -> Tuple[str, str]:
    year_i, month_i = (int(p) for p in ym.split("-"))
    month_label = f"{MONTH_NAMES[month_i]} {year_i}"
    if bakeoff_only:
        return (
            "the December 2026 calibration chapter ('Ten Dispatches')",
            f"the {len(entries)} calibration dispatches",
        )
    if include_calibration:
        return (
            month_label,
            f"the {len(entries)} entries from {month_label} (including the December calibration dispatches)",
        )
    return month_label, f"the {len(entries)} daily entries from {month_label}"


def build_pitch_prompt(
    ym: str,
    entries: List[Dict[str, Any]],
    include_calibration: bool,
    bakeoff_only: bool = False,
    prior_digest: str = "",
) -> str:
    heading_label, scope_note = _scope_labels(ym, entries, include_calibration, bakeoff_only)
    valid_ids = ", ".join(e["date"] for e in entries)
    corpus = "\n".join(_format_entry_for_prompt(e) for e in entries)
    num_pitches = 3 if len(entries) >= 6 else max(1, min(3, len(entries) // 2))

    prior_block = ""
    if prior_digest:
        prior_block = f"""
=== PRIOR MONTHLY ESSAYS (DO NOT REPEAT THESE THESES) ===
Earlier months already argued the propositions below. Do NOT re-pitch the same overarching claim in new clothes unless this month's entries directly overturn an earlier hinge:
{prior_digest}
"""

    return f"""You are pitching candidate briefs for the closed-book Monthly Essay covering {heading_label} in "AI 2027 & Beyond".

STRICT CLOSED-BOOK RULE:
- Do NOT use web search or bring in outside news, statistics, or anecdotes.
- Rely ONLY on {scope_note} below.
- Do NOT write essay prose yet, and do NOT run shell or file commands. Return ONLY the JSON object matching the schema.

EDITORIAL GOAL (DEPTH OVER BREADTH):
A Monthly Essay is NOT a month-in-review, digest, or grand unifying theory of everything that happened this month. Instead, it steps back from the daily cycle, leaves 80-90% of the month untouched, and develops ONE non-obvious institutional mechanism, paradox, or behavioral bind that only becomes visible when 2 to 4 entries from the file sit side by side.

YOUR TASK — PITCH {num_pitches} DISTINCT CANDIDATES (A, B, C):
- Make the {num_pitches} pitches genuinely orthogonal: minimize overlap in `focal_entries` and primary domains so each pitch explores a separate cut through the file rather than three wordings of the same macro-theme.
- For each pitch, choose **2 to 4 `focal_entries`** using ONLY valid IDs from:
  {valid_ids}
- Include a contrasting entry inside `focal_entries` when another dispatch in the month pushes back against or complicates the main pair.
- Avoid generic macro-sermons ("verification friction moves home," "affluent households pay for human contact"). Pinpoint a concrete institutional incentive—contract design, tort waivers, budget lock-in, professional liability, credibility traps—and test whether developing AI capabilities reinforce that equilibrium or overrun a brittle human stopgap.
- Where author and blind-pricer odds diverge sharply on a focal entry, consider what the blind pricer's premortem reveals about real institutional inertia.
{prior_block}
=== ENTRIES IN SCOPE ===
{corpus}
"""


def build_commission_prompt(
    ym: str,
    entries: List[Dict[str, Any]],
    pitch_slate: Dict[str, Any],
    effective_max_essays: int,
    min_entries_for_second: int,
    include_calibration: bool,
    bakeoff_only: bool = False,
    prior_digest: str = "",
) -> str:
    heading_label, scope_note = _scope_labels(ym, entries, include_calibration, bakeoff_only)
    valid_ids = ", ".join(e["date"] for e in entries)
    corpus = "\n".join(_format_entry_for_prompt(e) for e in entries)
    pitches_json = json.dumps(pitch_slate.get("candidates", []), indent=2, ensure_ascii=False)

    if effective_max_essays >= 2:
        second_gate_instructions = f"""SECOND-ESSAY THRESHOLD (DEFAULT = 1; HARD CAP = 2):
- Publishing **1** Monthly Essay is the strong norm (~80% of months, ~9-10 months per year). Do NOT inflate grades to commission two essays by default.
- You MUST always commission the single strongest essay first (`commission_primary`).
- You may commission a second essay (`commission_secondary`, bringing `commissioned` length to 2) ONLY if ALL FOUR conditions hold simultaneously:
  1. Corpus volume: at least {min_entries_for_second} entries are in scope (current count: {len(entries)}).
  2. Zero entry overlap: Essay #2 shares **0 `focal_entries`** with Essay #1.
  3. Orthogonal mechanism: Essay #2 examines a separate causal dynamic in different primary domains—never a corollary, flip side, or thematic cousin of Essay #1.
  4. Regret & perishability test: Essay #2's tension is already crystallized across 2-4 dispatches *this* month and would lose its sharp framing if left behind, rather than being an early sprout likely to recur with stronger evidence next month."""
    else:
        second_gate_instructions = """SINGLE-ESSAY MANDATE:
- For this run, commission **EXACTLY 1** essay (`commissioned` array length MUST be 1). Mark the winner `commission_primary` and the others `pass`."""

    prior_block = ""
    if prior_digest:
        prior_block = f"""
=== PRIOR MONTHLY ESSAYS (REJECT REPEATED THESES) ===
{prior_digest}
"""

    return f"""You are the sceptical Commissioning Editor (*The Economist* / *Financial Times* standard) selecting the closed-book Monthly Essay for {heading_label} in "AI 2027 & Beyond".

STRICT CLOSED-BOOK RULE:
- Rely ONLY on {scope_note} and the candidate pitches below. No outside facts or web search.

HOW TO EVALUATE THE PITCH SLATE:
1. **Emergent leverage (1 + 1 > 2):** Does holding these 2-4 entries together expose a mechanism or bind that no single daily entry already argued on its own?
2. **Real internal resistance:** Does the month's file contain genuine counter-pressure (a contrasting entry, a wide author-vs.-pricer split, or a jagged capability edge about to move) so the essay has real analytical tension rather than preaching a one-way moral?
3. **Specificity over macro-cliché:** Prefer concrete institutional mechanics over familiar sermons ("friction lands at home," "the rich buy human presence").
4. **Novelty vs. prior months:** Must open fresh territory compared with prior Monthly Essays.

You may tighten the winning pitch's `commissioned_thesis` and adjust its `focal_entries` (keeping 2-4 valid IDs from: {valid_ids}) if swapping or trimming an entry from the corpus sharpens the argument. In `editorial_guidance`, give the writer a crisp 1-3 sentence brief: what mechanism to unpack, what counter-argument or capability shift to pressure-test, and what trap or cliché to avoid.

{second_gate_instructions}
{prior_block}
=== CANDIDATE PITCH SLATE ===
{pitches_json}

=== ENTRIES IN SCOPE ===
{corpus}
"""


def build_draft_prompt(
    ym: str,
    all_entries: List[Dict[str, Any]],
    brief: Dict[str, Any],
    target_min_words: int,
    target_max_words: int,
    hard_min_words: int,
    hard_max_words: int,
    include_calibration: bool,
    bakeoff_only: bool = False,
    prior_digest: str = "",
    sibling_essay: Optional[Dict[str, Any]] = None,
) -> str:
    heading_label, _ = _scope_labels(ym, all_entries, include_calibration, bakeoff_only)
    entry_by_id = {e["date"]: e for e in all_entries}
    focal_ids = _dedupe_preserve_order(brief["focal_entries"])
    focal_corpus = "\n".join(_format_entry_for_prompt(entry_by_id[eid]) for eid in focal_ids)

    non_focal = [e for e in all_entries if e["date"] not in set(focal_ids)]
    guardrail_block = ""
    if non_focal:
        guardrail_lines = "\n".join(
            f"- {e['date']} ({e['domain']}): {e['title']}" for e in non_focal
        )
        guardrail_block = f"""
=== OTHER ENTRIES THIS MONTH (GUARDRAIL ONLY — DO NOT CITE OR DISCUSS) ===
These headlines are listed ONLY so you never make a false sweeping generalization (e.g., "no court pushed back this month") that contradicts another dispatch. Do NOT cite, summarize, or allude to any entry below:
{guardrail_lines}
"""

    prior_block = ""
    if prior_digest:
        prior_block = f"""
=== PRIOR MONTHLY ESSAYS (FOR CONTINUITY — DO NOT REPEAT) ===
{prior_digest}
"""

    sibling_block = ""
    if sibling_essay:
        sibling_block = f"""
=== COMPANION ESSAY ALREADY COMMISSIONED THIS MONTH (STAY DISTINCT) ===
Another essay is publishing alongside yours this month: "{sibling_essay['title']}" — {sibling_essay['summary']}
Do NOT overlap with its framing, opening move, or conclusion.
"""

    focal_list_str = ", ".join(focal_ids)
    role_noun = "Closing Essay" if bakeoff_only else "Monthly Essay"

    return f"""You are writing a closed-book {role_noun} for {heading_label} in "AI 2027 & Beyond".

STRICT CLOSED-BOOK & CONTEXT-ISOLATION RULES:
- Do NOT use web search or bring in any outside news, statistics, historical episodes, or anecdotes.
- Argue strictly from your **{len(focal_ids)} commissioned focal entries** below (`{focal_list_str}`). Leave the rest of the month on the cutting-room floor.
- Do NOT attempt to create files or run shell commands. Return ONLY the JSON object matching the schema.

COMMISSIONED BRIEF:
- Focal entries (cite EVERY ONE of these, and NO others): {focal_list_str}
- Commissioned thesis: {brief['commissioned_thesis']}
- Editor's guidance: {brief['editorial_guidance']}

VOICE & PROSE CRAFT (*Economist* / *Financial Times* long-view column):
- Unhurried, dry, economical, analytical, slightly sceptical. Short words over long ones; active verbs over nouns.
- Plain, concrete, declarative sentence-case title stating your argument (no puns, cute metaphors, or magazine-cover slogans).
- Ban AI-prose tics ("not X, but Y", "quietly rewriting", "underscores", "highlights", "landscape", "navigate", "pivotal", "unprecedented"), ban boilerplate concession openers ("That bet could still be overturned if regulators act..."), and ban fortune-cookie aphoristic kickers.

SHAPE & ARGUMENT ({target_min_words}-{target_max_words} words, hard bounds {hard_min_words}-{hard_max_words}; 5-7 continuous paragraphs):
- Write 5-7 continuous paragraphs with unbroken logical transitions—no section headings, no `* * *` dividers, no bullet lists.
- **Think rather than re-report:** Readers already have the daily entries. Do NOT pack raw statistics (acreage, gigawatts, citation counts, dollar totals) into passing clauses unless a specific magnitude is essential to a deduction. Lean on inline cross-references of the exact form `[natural phrase](entry:<id>)` instead.
- Never place a `[phrase](entry:<id>)` link inside parentheses, because the print book appends `(p. N)` right after each linked phrase.
- Cite every commissioned focal entry (`{focal_list_str}`) at least once via `[natural phrase](entry:<id>)`, and never cite any ID outside `{focal_list_str}`.
- **Develop one sustained line of thought:** Open directly on the concrete institutional bind or tension linking your focal entries. Unpack *why* the incentives operate that way, then test your argument honestly against the sharpest resistance in the brief—whether counter-evidence in a contrasting focal entry, institutional inertia surfaced by a blind-pricer premortem, or developing AI capabilities poised to overrun a clumsy present-day stopgap. Follow the durable incentives into how ordinary people actually bargain, work, spend, or deal with clerks, employers, courts, or family members, and close on a sharp, falsifiable claim naming one concrete sign over the next 12-18 months that would confirm or break it.
{sibling_block}{prior_block}
=== COMMISSIONED FOCAL ENTRIES (FULL TEXT) ===
{focal_corpus}
{guardrail_block}"""


def validate_pitch_slate(
    data: Dict[str, Any],
    valid_ids: set[str],
    expected_min: int,
) -> List[str]:
    errors: List[str] = []
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or len(candidates) < expected_min:
        return [f"Expected at least {expected_min} candidate pitches, got {len(candidates) if isinstance(candidates, list) else 0}"]

    seen_ids: set[str] = set()
    focal_sets: List[frozenset[str]] = []
    for idx, c in enumerate(candidates, start=1):
        if not isinstance(c, dict):
            errors.append(f"Candidate #{idx} is not an object")
            continue
        cid = str(c.get("id", "")).strip()
        if not cid or cid in seen_ids:
            errors.append(f"Candidate #{idx} has missing or duplicate id {cid!r}")
        seen_ids.add(cid)

        raw_focal = c.get("focal_entries")
        if not isinstance(raw_focal, list):
            errors.append(f"Pitch {cid}: focal_entries must be a list")
            continue
        focal = _dedupe_preserve_order([str(x) for x in raw_focal])
        c["focal_entries"] = focal
        if len(focal) < 2 or len(focal) > 4:
            errors.append(f"Pitch {cid}: expected 2-4 distinct focal_entries, got {len(focal)}")
        bad = sorted(set(focal) - valid_ids)
        if bad:
            errors.append(f"Pitch {cid}: unknown focal_entries {', '.join(bad)}")
        focal_sets.append(frozenset(focal))

        for field in ("working_title", "thesis", "internal_friction", "why_non_obvious"):
            if not str(c.get(field, "")).strip():
                errors.append(f"Pitch {cid}: missing {field}")

    if len(focal_sets) >= 2 and len(set(focal_sets)) == 1 and len(valid_ids) >= 5:
        errors.append("All candidate pitches selected the exact same focal_entries set; pitch distinct cuts through the month")

    return errors


def validate_and_normalize_commission(
    data: Dict[str, Any],
    valid_ids: set[str],
    effective_max_essays: int,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    errors: List[str] = []
    commissioned = data.get("commissioned")
    if not isinstance(commissioned, list) or not commissioned:
        return [], ["Commissioning output missing non-empty 'commissioned' list"]

    normalized: List[Dict[str, Any]] = []
    for idx, item in enumerate(commissioned[:effective_max_essays], start=1):
        if not isinstance(item, dict):
            errors.append(f"Commissioned item #{idx} is not an object")
            continue
        raw_focal = item.get("focal_entries")
        if not isinstance(raw_focal, list):
            errors.append(f"Commissioned #{idx}: focal_entries must be a list")
            continue
        focal = _dedupe_preserve_order([str(x) for x in raw_focal])
        if len(focal) < 2 or len(focal) > 4:
            errors.append(f"Commissioned #{idx}: expected 2-4 distinct focal_entries, got {len(focal)}")
        bad = sorted(set(focal) - valid_ids)
        if bad:
            errors.append(f"Commissioned #{idx}: unknown entry IDs {', '.join(bad)}")
        thesis = str(item.get("commissioned_thesis", "")).strip()
        guidance = str(item.get("editorial_guidance", "")).strip()
        if not thesis:
            errors.append(f"Commissioned #{idx}: missing commissioned_thesis")
        if not guidance:
            errors.append(f"Commissioned #{idx}: missing editorial_guidance")
        normalized.append({
            "pitch_id": str(item.get("pitch_id", "")).strip() or f"#{idx}",
            "focal_entries": focal,
            "commissioned_thesis": thesis,
            "editorial_guidance": guidance,
        })

    if errors:
        return [], errors

    if len(normalized) == 2:
        overlap = set(normalized[0]["focal_entries"]) & set(normalized[1]["focal_entries"])
        if overlap:
            log.warning(
                "Dropping second commissioned essay because focal_entries overlap with primary (%s).",
                ", ".join(sorted(overlap)),
            )
            normalized = normalized[:1]

    return normalized, []


def validate_essay(
    data: Dict[str, Any],
    valid_ids: set[str],
    focal_entries: List[str],
    min_words: int,
    max_words: int,
) -> List[str]:
    errors: List[str] = []
    title = str(data.get("title", "")).strip()
    summary = str(data.get("summary", "")).strip()
    essay = str(data.get("essay", "")).strip()

    if not title:
        errors.append("Missing title")
    if not summary:
        errors.append("Missing summary")
    if not essay:
        errors.append("Missing essay")
        return errors

    plain = book_prepare._strip_entry_links(essay)
    wc = len(re.findall(r"\S+", plain))
    if wc < min_words or wc > max_words:
        errors.append(f"Word count {wc} outside [{min_words}, {max_words}]")

    paras = [p.strip() for p in re.split(r"\n\s*\n", essay) if p.strip()]
    if len(paras) < 4 or len(paras) > 8:
        errors.append(f"Expected 5-7 continuous paragraphs (hard bounds 4-8), found {len(paras)}")

    if STRUCTURAL_MD_RE.search(essay):
        errors.append("Disallowed Markdown heading or bullet/numbered list in essay prose")

    if daily.DISALLOWED_HTML_RE.search(essay) or daily.MARKDOWN_IMG_RE.search(essay):
        errors.append("Disallowed HTML or markdown image found in essay")

    if PAREN_ENTRY_REF_RE.search(essay):
        errors.append("Do not place [phrase](entry:<id>) links inside parentheses")

    refs = list(book_prepare.ENTRY_REF_RE.finditer(essay))
    distinct_targets = {m.group(2) for m in refs}
    bad_ids = sorted(distinct_targets - valid_ids)
    if bad_ids:
        errors.append(f"Unknown entry IDs referenced: {', '.join(bad_ids)}")

    focal_set = set(focal_entries)
    outside_focal = sorted((distinct_targets & valid_ids) - focal_set)
    if outside_focal:
        errors.append(
            f"Cited entries outside commissioned focal_entries ({', '.join(outside_focal)}); cite ONLY {', '.join(focal_entries)}"
        )
    missing_focal = sorted(focal_set - distinct_targets)
    if missing_focal:
        errors.append(
            f"Missing inline [phrase](entry:<id>) citation for commissioned focal_entries: {', '.join(missing_focal)}"
        )

    return errors


def _invoke_agy_json(
    prompt: str,
    schema: Dict[str, Any],
    cfg: Dict[str, Any],
    step_label: str,
) -> Tuple[Dict[str, Any], str, float]:
    agy_bin = cfg.get("agy_bin", "agy")
    model = cfg.get("model", "gemini-4-neon-high")
    timeout_str = cfg.get("print_timeout", "10m")

    with tempfile.TemporaryDirectory(prefix=f"ai2027-monthly-{step_label}-") as tmpdir:
        schema_path = Path(tmpdir) / "schema.json"
        schema_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")

        cmd = [
            agy_bin,
            "-p",
            prompt,
            "--model",
            model,
            "--sandbox",
            "--disable-slash-commands",
            "--output-format",
            "json",
            "--json-schema",
            str(schema_path),
            "--print-timeout",
            timeout_str,
        ]
        log.info("Running agy [%s] (model=%s)...", step_label, model)
        t0 = time.monotonic()
        proc = subprocess.run(
            cmd,
            cwd=tmpdir,
            env=daily._sanitized_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=660,
        )
        elapsed = round(time.monotonic() - t0, 2)
        if proc.returncode != 0:
            raise RuntimeError(
                f"agy [{step_label}] exited {proc.returncode}: {(proc.stderr or proc.stdout)[-800:]}"
            )
        parsed, env = daily._extract_entry_json(proc.stdout)
        resolved = daily._extract_resolved_agy_model(env, model)
        return parsed, resolved, elapsed


def _invoke_claude_json(
    prompt: str,
    schema: Dict[str, Any],
    cfg: Dict[str, Any],
    step_label: str,
) -> Tuple[Dict[str, Any], str, str, float]:
    claude_bin = cfg.get("claude_bin", "/home/justing/.local/bin/claude")
    me_cfg = cfg.get("monthly_essay", {})
    editor_model = str(me_cfg.get("editor_model", "opus")).strip() or "opus"
    editor_effort = str(me_cfg.get("editor_effort", "medium")).strip() or "medium"

    with tempfile.TemporaryDirectory(prefix=f"ai2027-monthly-{step_label}-") as tmpdir:
        cmd = [
            claude_bin,
            "-p",
            "--model",
            editor_model,
            "--effort",
            editor_effort,
            "--output-format",
            "json",
            "--json-schema",
            json.dumps(schema),
            "--permission-mode",
            "dontAsk",
            "--no-session-persistence",
            "--disable-slash-commands",
            "--strict-mcp-config",
            "--tools",
            "",
            "--",
            prompt,
        ]
        log.info("Running claude [%s] (model=%s, effort=%s, closed-book)...", step_label, editor_model, editor_effort)
        t0 = time.monotonic()
        proc = subprocess.run(
            cmd,
            cwd=tmpdir,
            env=daily._sanitized_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=420,
            check=False,
        )
        elapsed = round(time.monotonic() - t0, 2)
        if proc.returncode != 0:
            raise RuntimeError(
                f"claude [{step_label}] exited {proc.returncode}: {(proc.stderr or proc.stdout)[-800:]}"
            )
        parsed, env = daily._extract_claude_json(proc.stdout)
        resolved = daily._extract_resolved_claude_model(env, editor_model)
        return parsed, resolved, editor_effort, elapsed


def _write_essay_md(
    out_path: Path,
    ym: str,
    data: Dict[str, Any],
    brief: Dict[str, Any],
    entries: List[Dict[str, Any]],
    include_calibration: bool,
    author_model: str,
    editor_model: str,
    editor_model_label: str,
    essay_index: int = 1,
    essay_total: int = 1,
    bakeoff_only: bool = False,
) -> int:
    essay = data["essay"].strip()
    wc = len(re.findall(r"\S+", book_prepare._strip_entry_links(essay)))
    author_label = daily._format_model_label(author_model)
    focal_yaml = "\n".join(f'  - "{eid}"' for eid in brief["focal_entries"])

    if bakeoff_only:
        lines = [
            "---",
            f"title: {daily._yaml_quote(data['title'].strip())}",
            'subtitle: "Closing Essay · Ten Dispatches"',
            f"summary: {daily._yaml_quote(data['summary'].strip())}",
            f"thesis: {daily._yaml_quote(brief['commissioned_thesis'])}",
            "focal_entries:",
            focal_yaml,
            f"word_count: {wc}",
            f'model: "{author_model}"',
            f'model_label: "{author_label}"',
        ]
        if editor_model:
            lines.append(f'editor_model: "{editor_model}"')
            lines.append(f'editor_model_label: "{editor_model_label}"')
        lines.extend(["---", "", essay, ""])
        fm = "\n".join(lines)
    else:
        year_i, month_i = (int(p) for p in ym.split("-"))
        last_day = calendar.monthrange(year_i, month_i)[1]
        pub_date = f"{ym}-{last_day:02d}"
        month_label = f"{MONTH_NAMES[month_i]} {year_i}"
        short_month = dt.date(year_i, month_i, 1).strftime("%b")
        scope = f"{ym} + calibration" if include_calibration else ym
        if essay_total > 1:
            roman = ROMAN.get(essay_index, str(essay_index))
            dateline = f"{month_label} · Monthly Essay {roman}"
            short_date = f"{short_month} essay {roman}"
        else:
            dateline = f"{month_label} · Monthly Essay"
            short_date = f"{short_month} essay"

        lines = [
            "---",
            f'month: "{ym}"',
            f'date: "{pub_date}"',
            f"essay_index: {essay_index}",
            f"essay_total: {essay_total}",
            f'dateline: "{dateline}"',
            f'short_date: "{short_date}"',
            f"title: {daily._yaml_quote(data['title'].strip())}",
            f"summary: {daily._yaml_quote(data['summary'].strip())}",
            f"thesis: {daily._yaml_quote(brief['commissioned_thesis'])}",
            "focal_entries:",
            focal_yaml,
            f'scope: "{scope}"',
            f"entry_count: {len(entries)}",
            f"word_count: {wc}",
            f'model: "{author_model}"',
            f'model_label: "{author_label}"',
        ]
        if editor_model:
            lines.append(f'editor_model: "{editor_model}"')
            lines.append(f'editor_model_label: "{editor_model_label}"')
        lines.extend(["---", "", essay, ""])
        fm = "\n".join(lines)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(fm, encoding="utf-8")
    return wc


def _git_commit_and_push(
    written_paths: List[Path],
    removed_paths: List[Path],
    audit_path: Path,
    ym: str,
    titles: List[str],
    cfg: Dict[str, Any],
    bakeoff_only: bool = False,
) -> None:
    git_cfg = cfg.get("git", {})
    if not git_cfg.get("auto_commit", False):
        return

    add_rels = [str(p.relative_to(REPO_ROOT)) for p in written_paths + [audit_path]]
    subprocess.run(["git", "add", "--", *add_rels], cwd=str(REPO_ROOT), check=True)

    for rp in removed_paths:
        rel_rm = str(rp.relative_to(REPO_ROOT))
        subprocess.run(["git", "rm", "--ignore-unmatch", "--", rel_rm], cwd=str(REPO_ROOT), check=True)

    commit_env = dict(os.environ)
    if git_cfg.get("author_name"):
        commit_env["GIT_AUTHOR_NAME"] = git_cfg["author_name"]
        commit_env["GIT_COMMITTER_NAME"] = git_cfg["author_name"]
    if git_cfg.get("author_email"):
        commit_env["GIT_AUTHOR_EMAIL"] = git_cfg["author_email"]
        commit_env["GIT_COMMITTER_EMAIL"] = git_cfg["author_email"]

    scope_tag = f"{ym}-bakeoff" if bakeoff_only else ym
    headline = titles[0] if len(titles) == 1 else f"{titles[0]} (+{len(titles) - 1} more)"
    subprocess.run(
        ["git", "commit", "-m", f"essay({scope_tag}): {headline}"],
        cwd=str(REPO_ROOT),
        env=commit_env,
        check=True,
    )
    if git_cfg.get("auto_push", False):
        remote = git_cfg.get("remote", "origin")
        branch = git_cfg.get("branch", "main")
        subprocess.run(["git", "push", remote, branch], cwd=str(REPO_ROOT), check=True)


def _default_target_month(tz_name: str) -> str:
    """Default to current local month, or previous month on days 1-3 (Persistent timer catch-up)."""
    today = dt.date.fromisoformat(daily._local_today(tz_name))
    if today.day <= 3:
        prev = today.replace(day=1) - dt.timedelta(days=1)
        return prev.strftime("%Y-%m")
    return today.strftime("%Y-%m")


def _compute_target_band(min_words: int, max_words: int, cfg_me: Dict[str, Any]) -> Tuple[int, int]:
    cfg_min = int(cfg_me.get("min_words", 640))
    cfg_max = int(cfg_me.get("max_words", 960))
    if min_words == cfg_min and max_words == cfg_max:
        return int(cfg_me.get("target_min_words", 700)), int(cfg_me.get("target_max_words", 900))
    span = max_words - min_words
    pad = min(60, max(0, span // 5))
    return min_words + pad, max_words - pad


def main() -> int:
    cfg = load_config()
    me_cfg = cfg.get("monthly_essay", {})
    default_ym = _default_target_month(cfg.get("timezone", "America/Los_Angeles"))

    ap = argparse.ArgumentParser(description="Generate closed-book Monthly Essay(s) via a 3-step editorial desk.")
    ap.add_argument("--month", default=default_ym, help="Target month in YYYY-MM format (default: current local month).")
    cal_grp = ap.add_mutually_exclusive_group()
    cal_grp.add_argument("--include-calibration", action="store_true", help="Include YYYY-bakeoff calibration dispatches.")
    cal_grp.add_argument("--no-calibration", action="store_true", help="Exclude calibration dispatches even for 2026-12.")
    cal_grp.add_argument("--bakeoff-only", action="store_true", help="Regenerate entries/YYYY-bakeoff/essay.md over the calibration dispatches only.")
    ap.add_argument(
        "--max-essays",
        type=int,
        choices=[1, 2],
        default=int(me_cfg.get("max_essays", 2)),
        help="Maximum essays that may be commissioned in one month (default: 2; clamped to 1 for <18 entries or --bakeoff-only).",
    )
    ap.add_argument("--no-editor", action="store_true", help="Run commissioning via agy instead of claude Opus.")
    ap.add_argument("--no-sub-editor", action="store_true", help="Skip the post-draft Claude Sub-Editor standfirst/headline pass.")
    ap.add_argument("--min-words", type=int, default=int(me_cfg.get("min_words", 640)), help="Hard minimum essay word count (default: 640).")
    ap.add_argument("--max-words", type=int, default=int(me_cfg.get("max_words", 960)), help="Hard maximum essay word count (default: 960).")
    ap.add_argument("--dry-run", action="store_true", help="Print the assembled Step 1/2/3 prompts and exit without calling models.")
    ap.add_argument("--overwrite", action="store_true", help="Overwrite existing Monthly Essay file(s) for this month.")
    ap.add_argument("--no-commit", action="store_true", help="Write files locally without git commit/push.")
    args = ap.parse_args()

    if not re.fullmatch(r"\d{4}-\d{2}", args.month):
        log.error("Invalid --month %r; expected YYYY-MM", args.month)
        return 2
    if args.min_words >= args.max_words:
        log.error("--min-words (%d) must be less than --max-words (%d)", args.min_words, args.max_words)
        return 2

    year_s = args.month.split("-")[0]
    include_cal = (not args.bakeoff_only) and (
        args.include_calibration or (args.month == "2026-12" and not args.no_calibration)
    )
    entries = _collect_entries(args.month, include_calibration=include_cal, bakeoff_only=args.bakeoff_only)
    if len(entries) < 2:
        log.error("Need at least 2 entries for %s, found %d", args.month, len(entries))
        return 1

    min_entries_for_second = int(me_cfg.get("min_entries_for_second", 18))
    effective_max_essays = (
        1
        if (args.bakeoff_only or len(entries) < min_entries_for_second)
        else min(2, args.max_essays)
    )
    target_min_words, target_max_words = _compute_target_band(args.min_words, args.max_words, me_cfg)

    essays_dir = REPO_ROOT / "entries" / "essays"
    primary_out = (
        REPO_ROOT / "entries" / f"{year_s}-bakeoff" / "essay.md"
        if args.bakeoff_only
        else essays_dir / f"{args.month}.md"
    )
    secondary_out = None if args.bakeoff_only else essays_dir / f"{args.month}-2.md"

    existing = [p for p in (primary_out, secondary_out) if p is not None and p.exists()]
    if existing and not args.overwrite and not args.dry_run:
        log.error("%s already exists; pass --overwrite to replace.", ", ".join(str(p) for p in existing))
        return 1

    prior_digest = "" if args.bakeoff_only else _load_prior_essays(args.month)
    pitch_prompt = build_pitch_prompt(
        args.month,
        entries,
        include_cal,
        bakeoff_only=args.bakeoff_only,
        prior_digest=prior_digest,
    )

    if args.dry_run:
        sample_focal = [e["date"] for e in entries[: min(3, len(entries))]]
        sample_brief = {
            "pitch_id": "A",
            "focal_entries": sample_focal,
            "commissioned_thesis": "<Commissioned 1-2 sentence thesis selected in Step 2>",
            "editorial_guidance": "<Commissioning editor's 1-3 sentence brief from Step 2>",
        }
        sample_draft_prompt = build_draft_prompt(
            args.month,
            entries,
            sample_brief,
            target_min_words,
            target_max_words,
            args.min_words,
            args.max_words,
            include_cal,
            bakeoff_only=args.bakeoff_only,
            prior_digest=prior_digest,
        )
        print("=== STEP 1: PITCH SLATE PROMPT ===")
        print(pitch_prompt)
        print("\n=== STEP 3 (PREVIEW WITH SAMPLE FOCAL ENTRIES): FOCUSED DRAFT PROMPT ===")
        print(sample_draft_prompt)
        scope_desc = "bakeoff only" if args.bakeoff_only else ("including calibration" if include_cal else "month only")
        use_claude_editor = bool(me_cfg.get("editor_enabled", True)) and not args.no_editor
        log.info(
            "Dry run complete: %d entries (%s), effective_max_essays=%d, editor=%s, target=%d-%d words (hard %d-%d), pitch prompt ~%d words, draft prompt ~%d words.",
            len(entries),
            scope_desc,
            effective_max_essays,
            "claude" if use_claude_editor else "agy",
            target_min_words,
            target_max_words,
            args.min_words,
            args.max_words,
            len(re.findall(r"\S+", pitch_prompt)),
            len(re.findall(r"\S+", sample_draft_prompt)),
        )
        return 0

    valid_ids = {e["date"] for e in entries}
    expected_pitches = 3 if len(entries) >= 6 else max(1, min(3, len(entries) // 2))
    pitch_schema = _pitch_slate_schema(min_candidates=expected_pitches, max_candidates=max(expected_pitches, 3))

    # --- STEP 1: Pitch Slate (agy) ---
    pitch_data, author_model, pitch_sec = _invoke_agy_json(pitch_prompt, pitch_schema, cfg, "pitch")
    pitch_errs = validate_pitch_slate(pitch_data, valid_ids, expected_pitches)
    if pitch_errs:
        log.warning("Pitch slate validation failed on attempt 1 (%s); retrying once...", "; ".join(pitch_errs))
        retry_pitch_prompt = (
            pitch_prompt
            + "\n\nVALIDATION ERRORS ON YOUR PREVIOUS PITCH SLATE (FIX ALL OF THESE):\n- "
            + "\n- ".join(pitch_errs)
        )
        pitch_data, author_model, extra_sec = _invoke_agy_json(retry_pitch_prompt, pitch_schema, cfg, "pitch-retry")
        pitch_sec = round(pitch_sec + extra_sec, 2)
        pitch_errs = validate_pitch_slate(pitch_data, valid_ids, expected_pitches)
        if pitch_errs:
            log.error("Pitch slate validation failed after retry: %s", "; ".join(pitch_errs))
            return 1

    log.info(
        "Step 1 complete (%.1fs): %d pitches (%s)",
        pitch_sec,
        len(pitch_data["candidates"]),
        "; ".join(f"{c['id']}: {c['focal_entries']}" for c in pitch_data["candidates"]),
    )

    # --- STEP 2: Commissioning (claude Opus closed-book by default, or agy with --no-editor) ---
    comm_prompt = build_commission_prompt(
        args.month,
        entries,
        pitch_data,
        effective_max_essays=effective_max_essays,
        min_entries_for_second=min_entries_for_second,
        include_calibration=include_cal,
        bakeoff_only=args.bakeoff_only,
        prior_digest=prior_digest,
    )
    comm_schema = _commission_schema(max_commissioned=effective_max_essays)
    use_claude_editor = bool(me_cfg.get("editor_enabled", True)) and not args.no_editor

    editor_model = ""
    editor_model_label = ""
    comm_sec = 0.0
    commissioned_briefs: List[Dict[str, Any]] = []
    comm_data: Dict[str, Any] = {}

    for attempt in (1, 2):
        try:
            if use_claude_editor:
                comm_data, editor_model, editor_effort, sec = _invoke_claude_json(
                    comm_prompt, comm_schema, cfg, f"commission-{attempt}"
                )
                editor_model_label = daily._format_model_label(editor_model, editor_effort)
            else:
                comm_data, editor_model, sec = _invoke_agy_json(
                    comm_prompt, comm_schema, cfg, f"commission-{attempt}"
                )
                editor_model_label = daily._format_model_label(editor_model)
            comm_sec = round(comm_sec + sec, 2)
            commissioned_briefs, comm_errs = validate_and_normalize_commission(
                comm_data, valid_ids, effective_max_essays
            )
            if not comm_errs:
                break
            log.warning("Commissioning validation failed on attempt %d: %s", attempt, "; ".join(comm_errs))
            comm_prompt = (
                comm_prompt
                + "\n\nVALIDATION ERRORS ON YOUR PREVIOUS COMMISSIONING JSON (FIX ALL OF THESE):\n- "
                + "\n- ".join(comm_errs)
            )
        except Exception as exc:
            if attempt == 2:
                raise
            log.warning("Commissioning attempt 1 raised %s; retrying once after 5s...", exc)
            time.sleep(5)

    if not commissioned_briefs:
        log.error("Commissioning failed to produce a valid brief.")
        return 1

    log.info(
        "Step 2 complete (%.1fs, editor=%s): commissioned %d essay(s) [%s] — %s",
        comm_sec,
        editor_model_label or editor_model,
        len(commissioned_briefs),
        "; ".join(f"{b['pitch_id']}->{b['focal_entries']}" for b in commissioned_briefs),
        comm_data.get("second_essay_decision", ""),
    )

    # --- STEP 3: Context-Isolated Focused Drafting (agy) ---
    drafted_results: List[Dict[str, Any]] = []
    total_commissioned = len(commissioned_briefs)
    for idx, brief in enumerate(commissioned_briefs, start=1):
        sibling = drafted_results[0]["data"] if idx == 2 and drafted_results else None
        draft_prompt = build_draft_prompt(
            args.month,
            entries,
            brief,
            target_min_words=target_min_words,
            target_max_words=target_max_words,
            hard_min_words=args.min_words,
            hard_max_words=args.max_words,
            include_calibration=include_cal,
            bakeoff_only=args.bakeoff_only,
            prior_digest=prior_digest,
            sibling_essay=sibling,
        )
        essay_data, draft_model, draft_sec = _invoke_agy_json(
            draft_prompt, ESSAY_SCHEMA, cfg, f"draft-{idx}"
        )
        author_model = draft_model
        errs = validate_essay(
            essay_data,
            valid_ids=valid_ids,
            focal_entries=brief["focal_entries"],
            min_words=args.min_words,
            max_words=args.max_words,
        )
        if errs:
            log.warning(
                "Essay #%d validation failed on attempt 1 (%s); running repair pass...",
                idx,
                "; ".join(errs),
            )
            repair_prompt = (
                draft_prompt
                + "\n\n=== YOUR PREVIOUS DRAFT (FAILED VALIDATION — REVISE IN PLACE) ===\n"
                + json.dumps(essay_data, indent=2, ensure_ascii=False)
                + "\n\nFIX EVERY VALIDATION ERROR BELOW WITHOUT ADDING OUTSIDE FACTS OR NON-FOCAL ENTRIES:\n- "
                + "\n- ".join(errs)
            )
            essay_data, draft_model, extra_sec = _invoke_agy_json(
                repair_prompt, ESSAY_SCHEMA, cfg, f"draft-{idx}-repair"
            )
            author_model = draft_model
            draft_sec = round(draft_sec + extra_sec, 2)
            errs = validate_essay(
                essay_data,
                valid_ids=valid_ids,
                focal_entries=brief["focal_entries"],
                min_words=args.min_words,
                max_words=args.max_words,
            )
            if errs:
                log.error("Essay #%d validation failed after repair: %s", idx, "; ".join(errs))
                return 1

        sub_editor_record: Optional[Dict[str, Any]] = None
        se_cfg = cfg.get("sub_editor") or {}
        if bool(se_cfg.get("enabled", True)) and not args.no_sub_editor:
            final_title, final_standfirst, sub_editor_record = run_sub_editor(
                kind="monthly_essay",
                title=essay_data["title"],
                working_summary=essay_data["summary"],
                essay=essay_data["essay"],
                cfg=cfg,
            )
            essay_data["title"] = final_title
            essay_data["summary"] = final_standfirst

        drafted_results.append({
            "index": idx,
            "brief": brief,
            "data": essay_data,
            "author_model": draft_model,
            "elapsed_sec": draft_sec,
            "sub_editor": sub_editor_record,
        })

    # Write Markdown file(s) only after all commissioned essays pass validation
    written_paths: List[Path] = []
    published_records: List[Dict[str, Any]] = []
    titles: List[str] = []

    for item in drafted_results:
        idx = item["index"]
        out_path = primary_out if idx == 1 else secondary_out
        assert out_path is not None
        wc = _write_essay_md(
            out_path=out_path,
            ym=args.month,
            data=item["data"],
            brief=item["brief"],
            entries=entries,
            include_calibration=include_cal,
            author_model=item["author_model"],
            editor_model=editor_model,
            editor_model_label=editor_model_label,
            essay_index=idx,
            essay_total=total_commissioned,
            bakeoff_only=args.bakeoff_only,
        )
        written_paths.append(out_path)
        title_clean = item["data"]["title"].strip()
        titles.append(title_clean)
        pub_rec: Dict[str, Any] = {
            "essay_index": idx,
            "path": str(out_path.relative_to(REPO_ROOT)),
            "pitch_id": item["brief"]["pitch_id"],
            "title": title_clean,
            "summary": item["data"]["summary"].strip(),
            "focal_entries": item["brief"]["focal_entries"],
            "word_count": wc,
            "elapsed_sec": item["elapsed_sec"],
        }
        if item.get("sub_editor"):
            pub_rec["sub_editor"] = item["sub_editor"]
        published_records.append(pub_rec)
        log.info("Wrote Monthly Essay #%d (%d words) -> %s", idx, wc, out_path)

    # Clean up stale YYYY-MM-2.md if an --overwrite run commissioned only 1 essay
    removed_paths: List[Path] = []
    if total_commissioned == 1 and secondary_out is not None and secondary_out.exists():
        secondary_out.unlink()
        removed_paths.append(secondary_out)
        log.info("Removed superseded second essay -> %s", secondary_out)

    # Write audit record in meta/monthly-essays/
    audit_stem = f"{year_s}-bakeoff" if args.bakeoff_only else args.month
    audit_path = REPO_ROOT / "meta" / "monthly-essays" / f"{audit_stem}.json"
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_payload = {
        "month": args.month,
        "scope": "bakeoff" if args.bakeoff_only else (f"{args.month}+calibration" if include_cal else args.month),
        "entry_count": len(entries),
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "author_model": author_model,
        "author_model_label": daily._format_model_label(author_model),
        "editor_model": editor_model,
        "editor_model_label": editor_model_label,
        "pitch_elapsed_sec": pitch_sec,
        "commission_elapsed_sec": comm_sec,
        "pitch_slate": pitch_data.get("candidates", []),
        "commissioning": {
            "evaluations": comm_data.get("evaluations", []),
            "second_essay_decision": comm_data.get("second_essay_decision", ""),
            "commissioned": commissioned_briefs,
        },
        "published": published_records,
    }
    audit_path.write_text(json.dumps(audit_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log.info("Wrote editorial audit log -> %s", audit_path)

    if not args.no_commit:
        _git_commit_and_push(
            written_paths=written_paths,
            removed_paths=removed_paths,
            audit_path=audit_path,
            ym=args.month,
            titles=titles,
            cfg=cfg,
            bakeoff_only=args.bakeoff_only,
        )
        log.info("Committed and pushed %s", ", ".join(p.name for p in written_paths))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
