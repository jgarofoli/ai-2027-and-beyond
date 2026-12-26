#!/usr/bin/env python3
"""Shared post-verification Sub-Editor desk for ai-2027-and-beyond.

Runs ONCE after an entry, Sunday Study, or Monthly Essay is locked and
fact-checked / peer-model reviewed. Uses an independent closed-book Claude Opus
pass (no web search, isolated temp dir, sanitized env) to:
  1. Generate 3 genuinely distinct standfirst candidates (stakes, mechanism,
     surprise/historical turn) and audit each against echo, jargon/tripwire,
     teaser-dodge, and fact-lock tests.
  2. Pick and tighten the winning one-sentence standfirst.
  3. Optionally tighten the headline (Option B) ONLY when the original headline
     genuinely trips a generalist reader or relies on stiff technical jargon,
     preserving all verified entities and figures.

Deterministic Python validation guards length, formatting, headline-echo, and
numeric fact-lock, with graceful fallback to the author's original title and
working summary on any subprocess or validation error.

CLI evaluation mode (read-only):
  python3 runner/standfirst.py --eval-recent
"""
from __future__ import annotations

import argparse
import glob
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

log = logging.getLogger("ai2027.standfirst")

SENSITIVE_ENV_PREFIXES = (
    "RESEND_",
    "GH_",
    "GITHUB_",
    "ANTHROPIC_",
    "OPENAI_",
    "AWS_",
    "STRIPE_",
)

MAX_TITLE_BY_KIND = {
    "daily": 90,
    "sunday_study": 120,
    "monthly_essay": 110,
}

KIND_LABELS = {
    "daily": "daily chronicle entry",
    "sunday_study": "weekly Sunday Study (quantitative stress test)",
    "monthly_essay": "closed-book Monthly Essay",
}

RAW_URL_RE = re.compile(r"https?://", re.IGNORECASE)
STRUCTURAL_MD_RE = re.compile(r"(?:^\s*#{1,6}\s+|\*\*|__|`)", re.MULTILINE)
INLINE_ITALIC_RE = re.compile(r"(?<![A-Za-z0-9_*])\*([^\s*](?:[^*\n]*?[^\s*])?)\*(?![A-Za-z0-9_*])")
# Match numbers that represent concrete claims: >=2 digits, decimals, or percentages.
CLAIM_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9])\$?(\d{1,3}(?:,\d{3})+|\d+\.\d+|\d{2,}|\d+%)(?![A-Za-z0-9])")
WORD_TOKEN_RE = re.compile(r"[a-z0-9']+")

SUB_EDITOR_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "candidates",
        "selected_id",
        "standfirst",
        "title",
        "title_changed",
        "rationale",
    ],
    "properties": {
        "candidates": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "angle", "text", "friction_check"],
                "properties": {
                    "id": {"type": "string", "enum": ["A", "B", "C"]},
                    "angle": {
                        "type": "string",
                        "minLength": 4,
                        "maxLength": 60,
                        "description": "Short angle label (e.g. 'stakes', 'mechanism', 'historical turn').",
                    },
                    "text": {
                        "type": "string",
                        "minLength": 25,
                        "maxLength": 200,
                        "description": "One crisp plain-English sentence (15-30 words, <=195 chars).",
                    },
                    "friction_check": {
                        "type": "string",
                        "minLength": 15,
                        "maxLength": 240,
                        "description": "Critique against headline-echo, jargon/tripwire, teaser-dodge, and fact-lock tests.",
                    },
                },
            },
        },
        "selected_id": {"type": "string", "enum": ["A", "B", "C"]},
        "standfirst": {
            "type": "string",
            "minLength": 25,
            "maxLength": 200,
            "description": "Final winning standfirst (may tighten the selected candidate). One sentence, <=195 chars.",
        },
        "title": {
            "type": "string",
            "minLength": 8,
            "maxLength": 120,
            "description": "Final headline. Keep original verbatim unless it genuinely trips a generalist reader or uses stiff jargon.",
        },
        "title_changed": {
            "type": "boolean",
            "description": "true only if title differs from the original headline.",
        },
        "rationale": {
            "type": "string",
            "minLength": 15,
            "maxLength": 280,
            "description": "One sentence explaining why the final standfirst won (and why the title changed, if it did).",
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


def _extract_claim_numbers(text: str) -> List[str]:
    """Return normalized numeric tokens (excluding trivial 1-digit counts)."""
    out: List[str] = []
    for m in CLAIM_NUMBER_RE.finditer(text or ""):
        raw = m.group(1).replace(",", "")
        out.append(raw)
    return out


def _number_supported(num_token: str, source_numbers: List[str], source_text_norm: str) -> bool:
    """Check whether a numeric token appears in or rounds cleanly from the locked source text."""
    clean = num_token.rstrip("%")
    if clean in source_text_norm:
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
        # Allow clean rounding (e.g. 82 matching 82.0 or 82.3, or 53 matching 52.87)
        if abs(val - sval) <= 0.6 and (val == int(val) or abs(val - sval) <= 0.11):
            return True
    return False


def _format_results_table_for_prompt(results_table: Optional[Dict[str, Any]]) -> str:
    if not isinstance(results_table, dict):
        return ""
    cols = results_table.get("columns") or []
    rows = results_table.get("rows") or []
    caption = str(results_table.get("caption") or "").strip()
    lines: List[str] = []
    if caption:
        lines.append(f"Caption: {caption}")
    if cols:
        lines.append(" | ".join(str(c) for c in cols))
    for r in rows:
        if isinstance(r, list):
            lines.append(" | ".join(str(x) for x in r))
    return "\n".join(lines)


def build_sub_editor_prompt(
    *,
    kind: str,
    title: str,
    working_summary: str,
    essay: str,
    allow_title_polish: bool = True,
    results_table: Optional[Dict[str, Any]] = None,
) -> str:
    kind_label = KIND_LABELS.get(kind, "essay")
    max_title = MAX_TITLE_BY_KIND.get(kind, 110)

    table_block = ""
    table_txt = _format_results_table_for_prompt(results_table)
    if table_txt:
        table_block = f"\n=== KEY RESULTS TABLE (LOCKED) ===\n{table_txt}\n"

    title_rule = (
        f"""HEADLINE RULE (OPTIONAL POLISH — HIGH BAR):
- Default to keeping the original headline VERBATIM (`title_changed: false`).
- ONLY revise `title` (`title_changed: true`) if the original genuinely trips a generalist reader, relies on stiff clinical/technical/modeling jargon (e.g. "clinical efficacy", "decision-threshold"), or is noticeably clunky.
- If you revise `title`: keep it plain, declarative sentence-case (no puns, riddles, metaphors, or rhetorical questions), <= {max_title} characters, and preserve every concrete verified figure or named entity from the original headline unless simplifying non-essential clutter."""
        if allow_title_polish
        else """HEADLINE RULE:
- Keep the original headline VERBATIM (`title_changed: false`). Do not alter `title`."""
    )

    return f"""You are the Chief Sub-Editor (*The Economist* / *Financial Times* standard) for "AI 2027 & Beyond".

The {kind_label} below is LOCKED and verified. Your job is to craft its **standfirst** — the italic one-sentence deck displayed directly beneath the headline on the website, in the print book, and in email — so the headline and standfirst work together as a seamless front door for a smart, busy reader outside this specialty.

HOW HEADLINE + STANDFIRST DIVIDE LABOR:
- **Headline:** States *what happened* (daily), *what the study found* (Sunday Study), or *the central claim* (Monthly Essay).
- **Standfirst:** States the **so what** — the concrete mechanism, human stake, or surprising consequence that makes a reader want paragraph 1.

HARD CRAFT RULES FOR `standfirst`:
1. **Zero headline echo:** The reader just read the headline. Do NOT repeat its main subject, verb, or opening setup. Start immediately with the stakes, mechanism, or consequence.
2. **Zero reader tripwires:** No academic, clinical, legal, or modeling jargon (e.g., never "decision-threshold model", "binding constraint", "minimally safe advice", "machine-targeted copy"). Every phrase must land cleanly on the first read.
3. **No weak teasers or clickbait:** Never dodge the point with "testing whether...", "raising questions about...", "highlighting how...", or cryptic references like "repeating medicine's experiment with X" without stating what that experiment actually did. State the real payoff plainly.
4. **Strictly fact-locked:** You are closed-book. Do NOT introduce any fact, figure, entity, or attribution not explicitly present in the locked text below.
5. **Dry *Economist* restraint:** One crisp sentence (15-30 words, max 195 characters). Plain prose — no hype, no exclamation marks, no "not X, but Y" antitheses, no fortune-cookie aphorisms, no raw URLs, no markdown bold (`**`). Single `*Title*` italics are allowed only for publication titles if needed.

{title_rule}

TOURNAMENT PROCESS (INSIDE THIS RESPONSE):
1. Draft 3 genuinely different standfirst candidates (`A`, `B`, `C`) — e.g., stakes/consequence, mechanism/incentive, and surprise/historical-turn.
2. Audit each candidate honestly in `friction_check` against: (a) headline echo, (b) generalist tripwires, (c) teaser-dodge, and (d) fact-lock.
3. Pick the winner (`selected_id`), tighten it if needed into `standfirst`, and explain in one sentence (`rationale`) why it beat the others (and why `title` changed, if it did).

=== ORIGINAL HEADLINE ===
{title.strip()}

=== AUTHOR'S WORKING SUMMARY (FOR REFERENCE ONLY — DO NOT MERELY PARAPHRASE) ===
{working_summary.strip()}

=== LOCKED ESSAY ===
{essay.strip()}
{table_block}
Return ONLY the JSON object matching the schema.
"""


def validate_sub_editor_result(
    res: Dict[str, Any],
    *,
    kind: str,
    orig_title: str,
    essay: str,
    allow_title_polish: bool = True,
    results_table: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Validate Sub-Editor output deterministically. Returns list of error strings."""
    errors: List[str] = []
    if not isinstance(res, dict):
        return ["Sub-Editor output is not a JSON object"]

    standfirst = str(res.get("standfirst") or "").strip()
    new_title = str(res.get("title") or "").strip()
    title_changed = bool(res.get("title_changed"))
    max_title = MAX_TITLE_BY_KIND.get(kind, 110)

    # 1. Standfirst basics
    if len(standfirst) < 25:
        errors.append(f"standfirst too short ({len(standfirst)} chars)")
    if len(standfirst) > 205:
        errors.append(f"standfirst too long ({len(standfirst)} chars > 205)")
    if "\n" in standfirst or "\r" in standfirst:
        errors.append("standfirst must be a single line without newlines")
    if RAW_URL_RE.search(standfirst):
        errors.append("standfirst contains a raw URL")
    if STRUCTURAL_MD_RE.search(standfirst):
        errors.append("standfirst contains disallowed markdown (** / # / `)")
    # Unbalanced asterisk check (after stripping valid *Title* pairs)
    stripped_italics = INLINE_ITALIC_RE.sub(r"\1", standfirst)
    if "*" in stripped_italics:
        errors.append("standfirst contains stray or unbalanced asterisk")

    # 2. Title basics
    if not allow_title_polish:
        if new_title != orig_title.strip():
            errors.append("title was altered despite allow_title_polish=False")
    else:
        if len(new_title) < 8:
            errors.append(f"title too short ({len(new_title)} chars)")
        if new_title != orig_title.strip() and len(new_title) > max_title + 5:
            errors.append(f"title too long ({len(new_title)} chars > {max_title + 5})")
        if "\n" in new_title or "\r" in new_title:
            errors.append("title must be a single line")
        if RAW_URL_RE.search(new_title) or STRUCTURAL_MD_RE.search(new_title):
            errors.append("title contains raw URL or disallowed markdown")
        if title_changed and new_title.endswith("?") and not orig_title.strip().endswith("?"):
            errors.append("revised title introduced a rhetorical question mark")

    # 3. Headline-echo prefix check (4+ identical opening words)
    effective_title = new_title if (allow_title_polish and new_title) else orig_title.strip()
    title_words = WORD_TOKEN_RE.findall(effective_title.lower())
    sf_words = WORD_TOKEN_RE.findall(standfirst.lower())
    if len(title_words) >= 4 and len(sf_words) >= 4 and title_words[:4] == sf_words[:4]:
        errors.append("standfirst repeats the opening 4 words of the headline")

    # 4. Numeric fact-lock against locked essay + original title + results table
    source_blob = "\n".join([
        orig_title or "",
        essay or "",
        _format_results_table_for_prompt(results_table),
    ])
    source_norm = source_blob.replace(",", "")
    source_nums = _extract_claim_numbers(source_blob)

    for num in _extract_claim_numbers(standfirst):
        if not _number_supported(num, source_nums, source_norm):
            errors.append(f"standfirst introduces unsupported number {num!r}")

    if allow_title_polish and new_title != orig_title.strip():
        for num in _extract_claim_numbers(new_title):
            if not _number_supported(num, source_nums, source_norm):
                errors.append(f"revised title introduces unsupported number {num!r}")

    return errors


def run_sub_editor(
    *,
    kind: str,
    title: str,
    working_summary: str,
    essay: str,
    cfg: Dict[str, Any],
    results_table: Optional[Dict[str, Any]] = None,
    timeout_sec: int = 180,
) -> Tuple[str, str, Dict[str, Any]]:
    """Run the post-verification Sub-Editor pass with graceful fallback.

    Returns `(final_title, final_standfirst, audit_record)`.
    Never raises on Claude or validation failures: falls back to `(title, working_summary)`.
    """
    orig_title = title.strip()
    orig_summary = working_summary.strip()
    se_cfg = cfg.get("sub_editor") or {}
    if not bool(se_cfg.get("enabled", True)):
        return orig_title, orig_summary, {
            "status": "disabled",
            "original_title": orig_title,
            "original_summary": orig_summary,
            "final_title": orig_title,
            "final_standfirst": orig_summary,
            "title_changed": False,
        }

    claude_bin = str(cfg.get("claude_bin", "/home/justing/.local/bin/claude"))
    model = str(se_cfg.get("model", "opus")).strip() or "opus"
    effort = str(se_cfg.get("effort", "medium")).strip() or "medium"
    allow_title_polish = bool(se_cfg.get("allow_title_polish", True))

    prompt = build_sub_editor_prompt(
        kind=kind,
        title=orig_title,
        working_summary=orig_summary,
        essay=essay,
        allow_title_polish=allow_title_polish,
        results_table=results_table,
    )

    t0 = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="ai2027-subeditor-") as tmpdir:
            cmd = [
                claude_bin,
                "-p",
                "--model", model,
                "--effort", effort,
                "--output-format", "json",
                "--json-schema", json.dumps(SUB_EDITOR_SCHEMA),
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
            raise RuntimeError(f"claude sub-editor rc={proc.returncode}: {(proc.stderr or proc.stdout)[:300]}")

        res, env = _extract_claude_json(proc.stdout)
        resolved_model = _extract_resolved_claude_model(env, model)
        errs = validate_sub_editor_result(
            res,
            kind=kind,
            orig_title=orig_title,
            essay=essay,
            allow_title_polish=allow_title_polish,
            results_table=results_table,
        )
        if errs:
            raise ValueError("; ".join(errs))

        final_standfirst = str(res["standfirst"]).strip()
        final_title = str(res["title"]).strip() if allow_title_polish else orig_title
        actual_title_changed = final_title != orig_title

        record: Dict[str, Any] = {
            "status": "applied",
            "kind": kind,
            "model": model,
            "effort": effort,
            "resolved_model": resolved_model,
            "elapsed_sec": elapsed,
            "allow_title_polish": allow_title_polish,
            "original_title": orig_title,
            "original_summary": orig_summary,
            "final_title": final_title,
            "final_standfirst": final_standfirst,
            "title_changed": actual_title_changed,
            "selected_id": res.get("selected_id", ""),
            "rationale": str(res.get("rationale") or "").strip(),
            "candidates": res.get("candidates", []),
        }
        log.info(
            "Sub-Editor [%s, %s, %.1fs]: title_changed=%s | standfirst=%r",
            kind,
            resolved_model,
            elapsed,
            actual_title_changed,
            final_standfirst,
        )
        return final_title, final_standfirst, record

    except Exception as exc:
        elapsed = round(time.monotonic() - t0, 2)
        log.warning("Sub-Editor failed for %s (%s); keeping original title/summary.", kind, exc)
        return orig_title, orig_summary, {
            "status": "fallback",
            "kind": kind,
            "model": model,
            "effort": effort,
            "elapsed_sec": elapsed,
            "error": str(exc)[:400],
            "original_title": orig_title,
            "original_summary": orig_summary,
            "final_title": orig_title,
            "final_standfirst": orig_summary,
            "title_changed": False,
        }


# ---------------------------------------------------------------------------
# Read-only CLI evaluation on recent published entries & test studies
# ---------------------------------------------------------------------------

def _parse_md_frontmatter_and_body(path: Path) -> Tuple[Dict[str, str], str]:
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
    return meta, body


def _eval_recent(cfg: Dict[str, Any], limit_daily: int = 4) -> int:
    targets: List[Tuple[str, str, Path, Optional[Dict[str, Any]]]] = []

    daily_paths = sorted(glob.glob(str(REPO_ROOT / "entries" / "202*" / "202*-*.md")))
    for p in daily_paths[-limit_daily:]:
        targets.append(("daily", Path(p).stem, Path(p), None))

    # Include latest published study or pilot v2 test study
    study_paths = sorted(glob.glob(str(REPO_ROOT / "entries" / "studies" / "*.md")))
    if study_paths:
        p = Path(study_paths[-1])
        targets.append(("sunday_study", f"study-{p.stem}", p, None))
    else:
        pilot = REPO_ROOT / "logs" / "test-runs" / "sunday-2026-12-27" / "2026-12-27.md"
        if pilot.exists():
            targets.append(("sunday_study", "pilot-v2-2026-12-27", pilot, None))

    essay_paths = sorted(glob.glob(str(REPO_ROOT / "entries" / "essays" / "*.md")))
    if essay_paths:
        p = Path(essay_paths[-1])
        targets.append(("monthly_essay", f"essay-{p.stem}", p, None))

    for kind, label, path, rtable in targets:
        meta, body = _parse_md_frontmatter_and_body(path)
        orig_title = meta.get("title", "")
        orig_summary = meta.get("summary", "")
        # Strip trailing Notes & Sources / endmatter if present in body
        essay_only = body.split("\n## ", 1)[0].strip()
        final_title, final_sf, rec = run_sub_editor(
            kind=kind,
            title=orig_title,
            working_summary=orig_summary,
            essay=essay_only,
            cfg=cfg,
            results_table=rtable,
        )
        print(f"=== {label} ({kind}) [{rec.get('status')}, {rec.get('elapsed_sec')}s] ===")
        print(f"  TITLE BEFORE : {orig_title}")
        if rec.get("title_changed"):
            print(f"  TITLE AFTER  : {final_title}  [POLISHED]")
        else:
            print("  TITLE AFTER  : (unchanged)")
        print(f"  SF BEFORE    : {orig_summary}")
        print(f"  SF AFTER     : {final_sf}")
        if rec.get("rationale"):
            print(f"  RATIONALE    : {rec['rationale']}")
        print()
    return 0


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    ap = argparse.ArgumentParser(description="Shared Sub-Editor desk for standfirsts & optional headline polish.")
    ap.add_argument("--eval-recent", action="store_true", help="Read-only before/after evaluation on recent pieces.")
    ap.add_argument("--limit-daily", type=int, default=4, help="How many recent daily entries to evaluate (default 4).")
    args = ap.parse_args()

    cfg = json.loads((REPO_ROOT / "config.json").read_text(encoding="utf-8"))
    if args.eval_recent:
        return _eval_recent(cfg, limit_daily=args.limit_daily)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
