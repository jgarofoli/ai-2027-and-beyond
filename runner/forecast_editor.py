#!/usr/bin/env python3
"""Post-verification Forecast Editor desk for ai-2027-and-beyond.

Runs ONCE after fact-checking passes and BEFORE blind cross-model forecast
pricing. Uses a gate-first closed-book Claude Opus pass (no web search,
isolated temp dir, sanitized env) to triage the author's draft `future.claim`
against four editorial gates:
  1. Active everyday-person framing (ordinary people—customers, workers,
     patients, students, households, small-shop owners—directly act, pay,
     wait, or hit friction; no back-office IT/B2B admin and no passive-voice
     ventriloquism like "people will be shut out").
  2. Single-clause structure (one clean bet, never bundled "A while B"
     two-tier splits that trigger conjunction-fallacy haircuts).
  3. Clear & meaningful scope (unambiguous horizon boundary; welcome both
     quiet-trend extensions and plain large-scale societal shifts without
     forcing artificial survey/settings-screen literalism).
  4. Visible bridge from the locked essay (grounded in the essay's mechanism
     and distinct from `future.ripple`, the unpriced second-order ripple).

Gate-first design (prevents "editor's itch"):
- If the author's original draft passes cleanly, the editor stops immediately
  (`author_draft_passes: true`, `rewrite_candidates: []`, `claim_changed: false`)
  and preserves the author's claim, odds, and calibration note verbatim.
- Only when the original trips a gate does the editor draft two alternatives
  (`B`, `C`) and pick the sharpest replacement, followed by a compact
  closed-book author recalibration pass (`agy`) so `odds_pct` and
  `calibration_note` stay genuinely authored by the drafting model before
  blind Opus pricing.

CLI evaluation mode (read-only):
  python3 runner/forecast_editor.py --eval-recent
"""
from __future__ import annotations

import argparse
import glob
import json
import logging
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent

log = logging.getLogger("ai2027.forecast_editor")

SENSITIVE_ENV_PREFIXES = (
    "RESEND_",
    "GH_",
    "GITHUB_",
    "ANTHROPIC_",
    "OPENAI_",
    "AWS_",
    "STRIPE_",
)

HORIZON_RE = re.compile(
    r"^By (end of |mid-|early |late |Q[1-4] |January |February |March |April |May |June |July |August |September |October |November |December )20(2[7-9]|3[0-5])$"
)
RAW_URL_RE = re.compile(r"https?://", re.IGNORECASE)
STRUCTURAL_MD_RE = re.compile(r"(?:^\s*#{1,6}\s+|\*\*|__|`)", re.MULTILINE)
# Quantitative claim tokens: percentages, comma-grouped/large numbers (>=100), or decimals.
# Deliberately excludes small integers like "18 months", "24-hour", or "top 10" to avoid
# brittle false-positive fallbacks on harmless durations and counts.
STAT_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9])\$?(\d+(?:\.\d+)?%|\d{1,3}(?:,\d{3})+|\d+\.\d+|\d{3,})(?![A-Za-z0-9])"
)
RUBRIC_LABEL_RE = re.compile(
    r"\b(base rate|outside view|inside view|counter-?argument|failure mode|early signal)\s*:",
    re.IGNORECASE,
)
REVISION_NARRATION_RE = re.compile(
    r"\b(lowered to|raised to|revised (?:from|to)|updated (?:from|to)|adjusted (?:from|to))\b",
    re.IGNORECASE,
)

FORECAST_EDITOR_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "author_draft_passes",
        "gate_audit",
        "rewrite_candidates",
        "claim",
        "horizon",
        "claim_changed",
        "rationale",
    ],
    "properties": {
        "author_draft_passes": {
            "type": "boolean",
            "description": "true if the author's draft already passes the editorial gates cleanly (in which case leave rewrite_candidates empty and keep claim/horizon verbatim).",
        },
        "gate_audit": {
            "type": "string",
            "minLength": 15,
            "maxLength": 320,
            "description": "1-2 sentence audit of the author's original claim against active everyday voice, single-clause structure, clear scope, and visible bridge from the essay.",
        },
        "rewrite_candidates": {
            "type": "array",
            "minItems": 0,
            "maxItems": 2,
            "description": "MUST be empty ([]) when author_draft_passes is true. Populate with 2 contrasting rewrites (B, C) ONLY when author_draft_passes is false.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "angle", "claim", "horizon", "audit_check"],
                "properties": {
                    "id": {"type": "string", "enum": ["B", "C"]},
                    "angle": {
                        "type": "string",
                        "minLength": 4,
                        "maxLength": 60,
                        "description": "Short label (e.g. 'everyday customer', 'large-scale shift', 'small-shop owner').",
                    },
                    "claim": {
                        "type": "string",
                        "minLength": 15,
                        "maxLength": 240,
                        "description": "One crisp, active-voice, single-clause sentence (15-28 words, <=240 chars).",
                    },
                    "horizon": {
                        "type": "string",
                        "minLength": 8,
                        "maxLength": 32,
                        "pattern": HORIZON_RE.pattern,
                        "description": "Unambiguous deadline boundary (e.g. 'By end of 2029', 'By mid-2029').",
                    },
                    "audit_check": {
                        "type": "string",
                        "minLength": 15,
                        "maxLength": 260,
                        "description": "Concise check against active everyday voice, single-clause structure, and visible essay bridge.",
                    },
                },
            },
        },
        "claim": {
            "type": "string",
            "minLength": 15,
            "maxLength": 240,
            "description": "Final winning claim. Must equal the author's original claim verbatim when author_draft_passes is true.",
        },
        "horizon": {
            "type": "string",
            "minLength": 8,
            "maxLength": 32,
            "pattern": HORIZON_RE.pattern,
            "description": "Final unambiguous deadline boundary matching the winning claim.",
        },
        "claim_changed": {
            "type": "boolean",
            "description": "true only if the final claim or horizon differs from the author's original.",
        },
        "rationale": {
            "type": "string",
            "minLength": 15,
            "maxLength": 280,
            "description": "One concise sentence explaining why the original passed or why the selected rewrite improved it.",
        },
    },
}

AUTHOR_RECAL_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["odds_pct", "calibration_note"],
    "properties": {
        "odds_pct": {
            "type": "integer",
            "minimum": 5,
            "maximum": 95,
            "description": "Calibrated probability (5-95%) anchored on an outside-view base rate before inside-view adjustment.",
        },
        "calibration_note": {
            "type": "string",
            "minLength": 40,
            "maxLength": 900,
            "description": "Flowing 2-3 tight sentences (60-100 words) of dry Economist prose weighing outside-view base rate, strongest failure reason, and one early observable signal. No raw URLs, no rubric labels, no fabricated survey percentages.",
        },
    },
}


def _sanitized_env() -> Dict[str, str]:
    return {
        k: v
        for k, v in os.environ.items()
        if not any(k.upper().startswith(p) for p in SENSITIVE_ENV_PREFIXES)
    }


def _extract_claude_json(stdout: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    text = stdout.strip()
    start = text.find("{")
    if start == -1:
        raise ValueError(f"No JSON object in claude stdout: {text[:300]}")
    env, _ = json.JSONDecoder().raw_decode(text, start)
    if env.get("is_error"):
        raise ValueError(f"claude returned error: {env.get('result')}")
    if isinstance(env.get("structured_output"), dict):
        return env["structured_output"], env
    res = env.get("result")
    if isinstance(res, dict):
        return res, env
    if isinstance(res, str):
        s = res.find("{")
        if s != -1:
            obj, _ = json.JSONDecoder().raw_decode(res, s)
            if isinstance(obj, dict):
                return obj, env
    raise ValueError(f"Unexpected claude envelope keys: {list(env.keys())}")


def _extract_resolved_claude_model(env: Dict[str, Any], fallback: str) -> str:
    usage = env.get("modelUsage")
    if isinstance(usage, dict) and usage:
        def _tokens(item: Tuple[str, Any]) -> int:
            v = item[1]
            if not isinstance(v, dict):
                return 0
            return sum(
                int(v.get(k, 0) or 0)
                for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")
            )

        fb = fallback.strip().lower()
        candidates = [(k, v) for k, v in usage.items() if isinstance(k, str) and k.strip()]
        if fb:
            matching = [c for c in candidates if fb in c[0].lower()]
            if matching:
                matching.sort(key=_tokens, reverse=True)
                return matching[0][0].strip()
        if candidates:
            candidates.sort(key=_tokens, reverse=True)
            return candidates[0][0].strip()
    direct = env.get("model")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    return fallback


def _extract_agy_json(stdout: str) -> Dict[str, Any]:
    text = stdout.strip()
    if not text:
        raise ValueError("agy returned empty stdout")
    envelope: Dict[str, Any] = {}
    try:
        envelope = json.loads(text)
    except json.JSONDecodeError:
        for line in reversed(text.splitlines()):
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    envelope = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue
    if not envelope:
        raise ValueError(f"Could not parse agy JSON output: {text[:300]}")
    resp = envelope.get("response")
    if isinstance(resp, dict):
        return resp
    if isinstance(resp, str):
        raw = resp.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        start = raw.find("{")
        if start == -1:
            raise ValueError(f"No JSON object in agy response: {raw[:300]}")
        obj, _ = json.JSONDecoder().raw_decode(raw, start)
        if isinstance(obj, dict):
            return obj
    if "odds_pct" in envelope and "calibration_note" in envelope:
        return envelope
    raise ValueError(f"Unexpected agy envelope keys: {list(envelope.keys())}")


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def _extract_stat_numbers(text: str) -> List[str]:
    return [m.group(1).replace(",", "") for m in STAT_NUMBER_RE.finditer(text or "")]


def _is_calendar_year(num_token: str) -> bool:
    return bool(re.fullmatch(r"20(1[5-9]|2[0-9]|3[0-9])", num_token))


def _number_supported(num_token: str, source_numbers: List[str], source_norm: str) -> bool:
    if _is_calendar_year(num_token):
        return True
    clean = num_token.rstrip("%")
    if clean in source_norm:
        return True
    try:
        val = float(clean)
    except ValueError:
        return False
    for s in source_numbers:
        sc = s.rstrip("%")
        try:
            sval = float(sc)
        except ValueError:
            continue
        if abs(val - sval) <= 0.6 and (val == int(val) or abs(val - sval) <= 0.11):
            return True
    return False


def build_forecast_editor_prompt(
    *,
    iso_date: str,
    domain: str,
    title: str,
    essay: str,
    orig_claim: str,
    orig_horizon: str,
    orig_ripple: str = "",
    recent_forecasts: str = "",
) -> str:
    ripple_block = (
        f"Further-out ripple (unpriced, read-only context — keep `claim` distinct from this): {orig_ripple.strip()}\n"
        if orig_ripple.strip()
        else ""
    )
    recent_block = (
        f"\n=== RECENT FORECASTS ON THE LEDGER (AVOID REPEATING TROPES) ===\n{recent_forecasts.strip()}\n"
        if recent_forecasts.strip()
        else ""
    )

    return f"""You are the Forecast Editor (*The Economist* / superforecaster discipline) for "AI 2027 & Beyond" ({iso_date}).

The daily essay below is LOCKED and fact-checked. Your job is **gate-first triage** on the author's draft priced Forecast (`future.claim` + `future.horizon`) BEFORE blind pricing.

KEEP BY DEFAULT:
- Do NOT rewrite a good forecast just to show off or polish wording.
- Evaluate the author's original draft FIRST against the four gates below.
- If it already passes cleanly, set `author_draft_passes: true`, leave `rewrite_candidates: []` EMPTY, set `claim_changed: false`, and return the original `claim` and `horizon` VERBATIM.
- ONLY draft two alternatives (`B`, `C`) and rewrite when the original genuinely fails one or more gates.

FOUR EDITORIAL GATES FOR `future.claim`:
1. **Active everyday-person voice:** Ordinary people—customers, workers, patients, students, households, readers, or small-shop owners—directly act, pay, wait, choose, or hit friction. Fail back-office IT/B2B/committee admin AND avoid passive-voice ventriloquism (write *"patients asking chatbots about chest pain hit a dead-end emergency screen"*, NOT *"people who describe symptoms will be shut out"*).
2. **Single-clause bet:** One concrete shift—fail bundled two-part *"A while B"* splits or *"either X or Y"* grabs that muddy pricing.
3. **Clear, meaningful scope:** Unambiguous horizon boundary (`By end of 2028`, `By mid-2029`, `By end of 2030`, etc.) and concrete enough to re-price honestly over the next year. Welcome BOTH surfacing & extending a quiet emerging friction AND stating a plain large-scale societal shift—do NOT force artificial *"tell a major national survey"* or *"check default settings"* phrasing when plain English is stronger.
4. **Visible bridge from the essay:** The connection to today's locked essay must be immediately visible (no unrelated leaps), and `claim` should stay distinct from `ripple` if present. Keep it 15-28 words (max 240 chars), one plain *Economist* sentence, no raw URLs, no markdown, and no invented statistics/percentages.

WHEN REWRITING (`author_draft_passes: false`):
- Draft `B` (closest active-voice everyday-person translation of the essay's mechanism) and `C` (an alternative everyday actor or plainer large-scale shift).
- Pick the sharper of `B` or `C` as `claim`, and if `claim` opens with a deadline phrase (e.g. "By end of 2029, ..."), match `horizon` verbatim.

=== ENTRY CONTEXT (LOCKED) ===
Domain: {domain}
Headline: {title.strip()}

LOCKED ESSAY:
{essay.strip()}

=== AUTHOR'S DRAFT FORECAST ===
Horizon: {orig_horizon.strip()}
Claim: {orig_claim.strip()}
{ripple_block}{recent_block}
Return ONLY the JSON object matching the schema.
"""


def validate_forecast_editor_result(
    res: Dict[str, Any],
    *,
    orig_claim: str,
    orig_horizon: str,
    essay: str,
) -> List[str]:
    """Validate Forecast Editor output deterministically."""
    errors: List[str] = []
    if not isinstance(res, dict):
        return ["Forecast Editor output is not a JSON object"]

    passes = bool(res.get("author_draft_passes"))
    claim = str(res.get("claim") or "").strip()
    horizon = str(res.get("horizon") or "").strip()
    changed = bool(res.get("claim_changed"))

    # If the gate passed, enforce exact verbatim pass-through
    if passes:
        if claim != orig_claim.strip() or horizon != orig_horizon.strip():
            errors.append("author_draft_passes=true but claim or horizon was altered")
        return errors

    if len(claim) < 15:
        errors.append(f"claim too short ({len(claim)} chars)")
    if len(claim) > 240:
        errors.append(f"claim too long ({len(claim)} chars > 240)")
    wc = _word_count(claim)
    if wc < 10 or wc > 36:
        errors.append(f"claim word count {wc} outside [10, 36]")
    if "\n" in claim or "\r" in claim:
        errors.append("claim must be a single line")
    if RAW_URL_RE.search(claim) or STRUCTURAL_MD_RE.search(claim):
        errors.append("claim contains raw URL or disallowed markdown")
    if not HORIZON_RE.match(horizon):
        errors.append(f"invalid horizon format: {horizon!r}")

    # Check single sentence (allow abbreviations like U.S., U.K., Dr., St., vs., e.g.)
    cleaned_abbrev = re.sub(r"\b(?:U\.S|U\.K|Dr|Mr|Mrs|Ms|St|vs|e\.g|i\.e)\.", "ABBREV", claim)
    if re.search(r"[.!?]\s+[A-Z\"']", cleaned_abbrev):
        errors.append("claim contains multiple sentences")

    # If claim states a "By ... 20XX" deadline, ensure year matches horizon year
    h_year_m = re.search(r"(20\d{2})", horizon)
    c_deadline_m = re.search(r"\bBy\b[^.,;]{0,24}\b(20\d{2})\b", claim)
    if h_year_m and c_deadline_m and h_year_m.group(1) != c_deadline_m.group(1):
        errors.append(
            f"claim deadline year ({c_deadline_m.group(1)}) disagrees with horizon ({horizon})"
        )

    # Relaxed numeric fact-lock when changed: block invented percentages/large stats
    if changed or claim != orig_claim.strip():
        source_blob = "\n".join([essay or "", orig_claim or ""])
        source_norm = source_blob.replace(",", "")
        source_nums = _extract_stat_numbers(source_blob)
        for num in _extract_stat_numbers(claim):
            if not _number_supported(num, source_nums, source_norm):
                errors.append(f"revised claim introduces unsupported statistic {num!r}")

    return errors


def run_forecast_editor(
    *,
    iso_date: str,
    domain: str,
    title: str,
    essay: str,
    orig_claim: str,
    orig_horizon: str,
    cfg: Dict[str, Any],
    orig_ripple: str = "",
    recent_forecasts: str = "",
    timeout_sec: int = 180,
) -> Tuple[str, str, bool, Dict[str, Any]]:
    """Run the gate-first post-verification Forecast Editor pass with graceful fallback.

    Returns `(final_claim, final_horizon, claim_changed, audit_record)`.
    Never raises on Claude or validation failures: falls back to original claim.
    """
    o_claim = orig_claim.strip()
    o_horizon = orig_horizon.strip()
    fe_cfg = cfg.get("forecast_editor") or {}
    if not bool(fe_cfg.get("enabled", True)):
        return o_claim, o_horizon, False, {
            "status": "disabled",
            "original_claim": o_claim,
            "original_horizon": o_horizon,
            "final_claim": o_claim,
            "final_horizon": o_horizon,
            "claim_changed": False,
        }

    claude_bin = str(cfg.get("claude_bin", "/home/justing/.local/bin/claude"))
    model = str(fe_cfg.get("model", "opus")).strip() or "opus"
    effort = str(fe_cfg.get("effort", "medium")).strip() or "medium"

    prompt = build_forecast_editor_prompt(
        iso_date=iso_date,
        domain=domain,
        title=title,
        essay=essay,
        orig_claim=o_claim,
        orig_horizon=o_horizon,
        orig_ripple=orig_ripple,
        recent_forecasts=recent_forecasts,
    )

    t0 = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="ai2027-forecast-editor-") as tmpdir:
            cmd = [
                claude_bin,
                "-p",
                "--model", model,
                "--effort", effort,
                "--output-format", "json",
                "--json-schema", json.dumps(FORECAST_EDITOR_SCHEMA),
                "--permission-mode", "dontAsk",
                "--no-session-persistence",
                "--disable-slash-commands",
                "--strict-mcp-config",
                "--tools", "",
                "--",
                prompt,
            ]
            proc = subprocess.run(
                cmd,
                cwd=tmpdir,
                env=_sanitized_env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                check=False,
            )
        elapsed = round(time.monotonic() - t0, 2)
        if proc.returncode != 0:
            raise RuntimeError(
                f"claude forecast-editor rc={proc.returncode}: {(proc.stderr or proc.stdout)[:300]}"
            )

        res, env = _extract_claude_json(proc.stdout)
        resolved_model = _extract_resolved_claude_model(env, model)
        errs = validate_forecast_editor_result(
            res,
            orig_claim=o_claim,
            orig_horizon=o_horizon,
            essay=essay,
        )
        if errs:
            raise ValueError("; ".join(errs))

        passes = bool(res.get("author_draft_passes"))
        final_claim = o_claim if passes else str(res["claim"]).strip()
        final_horizon = o_horizon if passes else str(res["horizon"]).strip()
        actual_changed = (not passes) and ((final_claim != o_claim) or (final_horizon != o_horizon))

        record: Dict[str, Any] = {
            "status": "applied",
            "model": model,
            "effort": effort,
            "resolved_model": resolved_model,
            "elapsed_sec": elapsed,
            "author_draft_passes": passes,
            "gate_audit": str(res.get("gate_audit") or "").strip(),
            "original_claim": o_claim,
            "original_horizon": o_horizon,
            "final_claim": final_claim,
            "final_horizon": final_horizon,
            "claim_changed": actual_changed,
            "rationale": str(res.get("rationale") or "").strip(),
            "rewrite_candidates": res.get("rewrite_candidates", []),
        }
        log.info(
            "Forecast Editor [%s, %.1fs]: passes=%s | claim_changed=%s | claim=%r",
            resolved_model,
            elapsed,
            passes,
            actual_changed,
            final_claim,
        )
        return final_claim, final_horizon, actual_changed, record

    except Exception as exc:
        elapsed = round(time.monotonic() - t0, 2)
        log.warning("Forecast Editor failed (%s); keeping original claim.", exc)
        return o_claim, o_horizon, False, {
            "status": "fallback",
            "model": model,
            "effort": effort,
            "elapsed_sec": elapsed,
            "error": str(exc)[:400],
            "original_claim": o_claim,
            "original_horizon": o_horizon,
            "final_claim": o_claim,
            "final_horizon": o_horizon,
            "claim_changed": False,
        }


def validate_author_recalibration(
    res: Dict[str, Any],
    *,
    essay: str,
    sources_txt: str,
    claim: str,
    horizon: str,
) -> List[str]:
    """Validate closed-book author recalibration (hygiene + relaxed stat-only fact-lock).

    Blocks fabricated percentages or large unverified statistics while allowing
    harmless prose durations ("18 months", "30 months") and small counts ("top 10").
    """
    errors: List[str] = []
    if not isinstance(res, dict):
        return ["Author recalibration output is not a JSON object"]
    odds = res.get("odds_pct")
    if not isinstance(odds, int) or not (5 <= odds <= 95):
        errors.append(f"odds_pct must be int in [5, 95], got {odds!r}")
    note = str(res.get("calibration_note") or "").strip()
    wc_note = _word_count(note)
    if wc_note < 15 or wc_note > 130:
        errors.append(f"calibration_note word count {wc_note} outside [15, 130]")
    if len(note) > 950:
        errors.append(f"calibration_note length {len(note)} exceeds 950 chars")
    if RAW_URL_RE.search(note) or STRUCTURAL_MD_RE.search(note):
        errors.append("calibration_note contains raw URL or disallowed markdown")
    if RUBRIC_LABEL_RE.search(note):
        errors.append("calibration_note contains disallowed rubric label")
    if REVISION_NARRATION_RE.search(note):
        errors.append("calibration_note contains revision narration")

    # Stat-only numeric fact-lock: catches fabricated % and large/decimal stats
    source_blob = "\n".join([essay or "", sources_txt or "", claim or "", horizon or "", f"{odds}%"])
    source_norm = source_blob.replace(",", "")
    source_nums = _extract_stat_numbers(source_blob)
    for num in _extract_stat_numbers(note):
        if not _number_supported(num, source_nums, source_norm):
            errors.append(
                f"calibration_note introduces unverified statistic {num!r} post-fact-check"
            )
    return errors


def recalibrate_author_forecast(
    *,
    iso_date: str,
    title: str,
    essay: str,
    sources: List[Dict[str, Any]],
    new_claim: str,
    new_horizon: str,
    agy_bin: str,
    model: str,
    rut_hint: str = "",
    timeout_str: str = "4m",
) -> Tuple[int, str, float]:
    """Closed-book author recalibration via agy after Forecast Editor reframes a claim.

    Keeps the author's probability & calibration_note genuinely from the author
    model (preserving cross-model ensemble independence with the blind pricer)
    while blocking unverified survey percentages from entering calibration_note.
    """
    sources_txt = "\n".join(
        f"- {s.get('outlet')} ({s.get('date')}): {s.get('title')}"
        + (f" — {s.get('note')}" if str(s.get("note", "")).strip() else "")
        for s in (sources or [])
    )
    rut_line = f" ({rut_hint.strip()})" if rut_hint.strip() else ""
    prompt = f"""You are the author of today's "AI 2027 & Beyond" entry ({iso_date}).
Your Forecast Editor tightened the entry's forecast claim into a cleaner, active-voice everyday-person bet.

Do NOT run web searches, create files, or run shell commands. Work strictly from the locked essay and verified source notes below.

YOUR TASK:
1. Price the revised forecast claim (`odds_pct`, integer 5-95) independently from an outside-view base rate before inside-view adjustment{rut_line}.
2. Write a fresh `calibration_note` (2-3 tight sentences, **60-100 words**, hard cap 125 words) of dry Economist prose matching THIS revised claim:
   - Weigh the outside-view reference class as qualitative judgment (do NOT invent unverified historical percentages or survey figures—only cite statistics already present in the locked essay or verified source notes below).
   - State the strongest reason the claim could fail by `{new_horizon}`.
   - Name one concrete early observable signal to watch over the next year.
   - NO rubric labels ("Base rate:", "Counter-argument:"), NO revision narration ("Lowered to X%", "Revised from..."), and NO raw URLs.

=== LOCKED ENTRY ===
Title: {title.strip()}

ESSAY:
{essay.strip()}

VERIFIED SOURCE NOTES:
{sources_txt}

=== REVISED FORECAST TO CALIBRATE ===
Horizon: {new_horizon.strip()}
Claim: {new_claim.strip()}

Return ONLY the JSON object matching the schema.
"""
    total_elapsed = 0.0
    with tempfile.TemporaryDirectory(prefix="ai2027-recal-") as tmpdir:
        schema_path = Path(tmpdir) / "author-recal-schema.json"
        schema_path.write_text(json.dumps(AUTHOR_RECAL_SCHEMA, indent=2), encoding="utf-8")
        cur_prompt = prompt
        last_err = ""
        for attempt in (1, 2):
            cmd = [
                agy_bin,
                "--model", model,
                "--sandbox",
                "--mode", "auto",
                "--output-format", "json",
                "--json-schema", str(schema_path),
                "--disable-slash-commands",
                "--print-timeout", timeout_str,
                "-p", cur_prompt,
            ]
            t0 = time.monotonic()
            proc = subprocess.run(
                cmd,
                cwd=tmpdir,
                env=_sanitized_env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
            total_elapsed = round(total_elapsed + (time.monotonic() - t0), 2)
            if proc.returncode != 0:
                raise RuntimeError(f"agy author-recal rc={proc.returncode}: {(proc.stderr or proc.stdout)[:300]}")

            res = _extract_agy_json(proc.stdout)
            errs = validate_author_recalibration(
                res,
                essay=essay,
                sources_txt=sources_txt,
                claim=new_claim,
                horizon=new_horizon,
            )
            if not errs:
                return int(res["odds_pct"]), str(res["calibration_note"]).strip(), total_elapsed

            last_err = "; ".join(errs)
            if attempt == 1:
                log.info("Author recalibration attempt 1 failed (%s); running 1 quick trim/repair retry...", last_err)
                cur_prompt = (
                    prompt
                    + "\n\n=== YOUR PREVIOUS RECALIBRATION FAILED VALIDATION (FIX IN PLACE) ===\n"
                    + f"Error: {last_err}\n"
                    + f"Previous JSON: {json.dumps(res, ensure_ascii=False)}\n"
                    + "Tighten `calibration_note` to 2-3 crisp sentences (60-100 words) with zero unverified statistics and return ONLY the corrected JSON."
                )
        raise ValueError(last_err)


# ---------------------------------------------------------------------------
# Read-only CLI evaluation on recent published daily entries
# ---------------------------------------------------------------------------

def _parse_md_frontmatter_and_essay(path: Path) -> Tuple[Dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    fm_raw, body = parts[1], parts[2].strip()
    meta: Dict[str, str] = {}
    for line in fm_raw.splitlines():
        m = re.match(r"^([a-zA-Z0-9_]+):\s*(.+)$", line)
        if m:
            k, v = m.group(1), m.group(2).strip()
            if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                try:
                    v = json.loads(v) if v.startswith('"') else v[1:-1]
                except Exception:
                    v = v[1:-1]
            meta[k] = str(v)
    essay_section = body
    if "## Essay" in body:
        essay_section = body.split("## Essay", 1)[1]
    essay_only = essay_section.split("\n## ", 1)[0].strip()
    return meta, essay_only


def _eval_recent(cfg: Dict[str, Any], limit_daily: int = 5) -> int:
    daily_paths = sorted(glob.glob(str(REPO_ROOT / "entries" / "202*" / "202*-*.md")))
    for p_str in daily_paths[-limit_daily:]:
        p = Path(p_str)
        meta, essay = _parse_md_frontmatter_and_essay(p)
        iso_date = meta.get("date", p.stem)
        domain = meta.get("domain", "")
        title = meta.get("title", "")
        orig_claim = meta.get("forecast_claim", "")
        orig_horizon = meta.get("forecast_horizon", "")
        orig_ripple = meta.get("forecast_ripple", "")
        if not orig_claim:
            continue
        final_claim, final_horizon, changed, rec = run_forecast_editor(
            iso_date=iso_date,
            domain=domain,
            title=title,
            essay=essay,
            orig_claim=orig_claim,
            orig_horizon=orig_horizon,
            orig_ripple=orig_ripple,
            cfg=cfg,
        )
        print(
            f"=== {iso_date} ({domain}) [{rec.get('status')}, {rec.get('elapsed_sec')}s, "
            f"passes={rec.get('author_draft_passes')}, changed={changed}] ==="
        )
        print(f"  BEFORE ({orig_horizon}): {orig_claim}")
        print(f"  AFTER  ({final_horizon}): {final_claim}")
        if rec.get("gate_audit"):
            print(f"  AUDIT    : {rec['gate_audit']}")
        if rec.get("rationale"):
            print(f"  RATIONALE: {rec['rationale']}")
        print()
    return 0


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    ap = argparse.ArgumentParser(description="Post-verification Forecast Editor desk.")
    ap.add_argument("--eval-recent", action="store_true", help="Read-only before/after evaluation on recent daily entries.")
    ap.add_argument("--limit-daily", type=int, default=5, help="How many recent daily entries to evaluate (default 5).")
    args = ap.parse_args()

    cfg = json.loads((REPO_ROOT / "config.json").read_text(encoding="utf-8"))
    if args.eval_recent:
        return _eval_recent(cfg, limit_daily=args.limit_daily)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
