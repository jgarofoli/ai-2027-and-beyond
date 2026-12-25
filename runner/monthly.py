#!/usr/bin/env python3
"""Closed-book monthly horizontal synthesis generator for ai-2027-and-beyond.

Reads the target month's entries from entries/YYYY/YYYY-MM-*.md (and, for
2026-12 only unless overridden, the ten calibration dispatches in
entries/2026-bakeoff/), runs `agy -p` in an isolated empty temp directory with
sanitized env and strict JSON schema, validates all `[label](entry:<id>)`
cross-references, writes entries/syntheses/YYYY-MM.md, and optionally commits
and pushes to git.

Usage:
  python3 runner/monthly.py --month 2026-12 --dry-run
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
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "book"))

import prepare as book_prepare  # noqa: E402
from runner import daily  # noqa: E402
from runner.notify import load_config  # noqa: E402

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

SYNTHESIS_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "summary", "essay"],
    "properties": {
        "title": {
            "type": "string",
            "minLength": 10,
            "maxLength": 110,
            "description": "Plain, concrete, declarative sentence-case title (no magazine puns or aphorisms).",
        },
        "summary": {
            "type": "string",
            "minLength": 30,
            "maxLength": 240,
            "description": "One-sentence dry summary for the archive index.",
        },
        "essay": {
            "type": "string",
            "minLength": 1200,
            "description": "3-5 continuous paragraphs of closed-book horizontal synthesis with inline [label](entry:<id>) links.",
        },
    },
}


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
            for md_path in sorted(p for p in cal_dir.glob("*.md") if p.name != "synthesis.md"):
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


def _load_prior_syntheses(ym: str, max_prior: int = 4) -> str:
    """Load a compact digest of prior months' syntheses so theses compound rather than repeat."""
    synth_dir = REPO_ROOT / "entries" / "syntheses"
    if not synth_dir.exists():
        return ""
    import yaml

    prior_files = sorted(p for p in synth_dir.glob("*.md") if p.stem < ym)
    if not prior_files:
        return ""
    blocks: List[str] = []
    for p in prior_files[-max_prior:]:
        raw = p.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.DOTALL)
        if not m:
            continue
        fm = yaml.safe_load(m.group(1)) or {}
        body = m.group(2).strip()
        paras = [book_prepare._strip_entry_links(pr.strip()) for pr in re.split(r"\n\s*\n", body) if pr.strip()]
        closing = paras[-1] if paras else ""
        title = str(fm.get("title", p.stem)).strip()
        summary = str(fm.get("summary", "")).strip()
        blocks.append(
            f"- {p.stem} — \"{title}\": {summary}\n"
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


def build_prompt(
    ym: str,
    entries: List[Dict[str, Any]],
    include_calibration: bool,
    min_words: int,
    max_words: int,
    bakeoff_only: bool = False,
) -> str:
    year_i, month_i = (int(p) for p in ym.split("-"))
    month_label = f"{MONTH_NAMES[month_i]} {year_i}"
    if bakeoff_only:
        heading_label = "the December 2026 calibration chapter ('Ten Dispatches')"
        scope_note = f"the {len(entries)} calibration dispatches"
    elif include_calibration:
        heading_label = month_label
        scope_note = f"the {len(entries)} entries from {month_label} (including the December calibration dispatches)"
    else:
        heading_label = month_label
        scope_note = f"the {len(entries)} daily entries from {month_label}"

    valid_ids = ", ".join(e["date"] for e in entries)
    corpus = "\n".join(_format_entry_for_prompt(e) for e in entries)
    prior_block = ""
    if not bakeoff_only:
        prior_digest = _load_prior_syntheses(ym)
        if prior_digest:
            prior_block = f"""
=== PRIOR MONTHLY SYNTHESES (BUILD ON OR REVISE; DO NOT REPEAT PRIOR THESES) ===
Earlier months committed to the theses and 12-18 month hinges below. Do NOT repeat the same overarching sermon; notice where this month's entries reinforce, complicate, or overturn an earlier hinge:
{prior_digest}
"""

    return f"""You are writing the closed-book horizontal synthesis for {heading_label} for "AI 2027 & Beyond".

STRICT CLOSED-BOOK RULE:
- Do NOT use web search or bring in any outside news, statistics, or anecdotes.
- Rely ONLY on the entries provided below ({scope_note}).
- Do NOT attempt to create files or run shell commands. Return ONLY the JSON object matching the schema.

VOICE & STYLE (Economist register):
- Dry, economical, analytical, slightly sceptical. Short words over long ones; active verbs over nouns.
- Plain, concrete, declarative sentence-case title (e.g., "Where liability locks habits in, and where stopgaps break"). No cute metaphors, puns, or magazine-cover slogans.
- Ban AI-prose tics ("not X, but Y", "quietly rewriting", "underscores", "highlights", "landscape", "navigate", "pivotal", "unprecedented"), ban boilerplate concession openers ("That bet could still be overturned if regulators act or households shrug..."), and ban fortune-cookie aphoristic kickers.

STRUCTURE (TWO MOVEMENTS — COLLISIONS, THEN RATCHETS VS. STOPGAPS):
- Target {min_words}-{max_words} words across 4-5 continuous paragraphs (no section headings, no bullet lists).
- **First movement (2 paragraphs — selective collisions, NOT a roll call):** Do NOT inventory every entry or re-recite headline figures, and do NOT spend a paragraph classifying the chronicle's own historical analogies into "reversals vs. repeats" (keep your eye on society, not our literary device). Instead, select **4-7 entries** from different domains whose incentives compound or collide inside the same household, workplace, or local budget—and surface at least one entry in the set that *cuts against* or complicates the dominant pattern so tension comes from the dispatches themselves. Cite referenced entries inline using Markdown links of the exact form `[natural phrase](entry:<id>)`, using ONLY valid entry IDs from this list:
  {valid_ids}
- Never place a `[phrase](entry:<id>)` link inside parentheses, because the print book appends `(p. N)` right after each linked phrase.
- **Second movement (2-3 paragraphs — everyday behavior under jagged, developing intelligence):** Do NOT end by recapping the forecast ledger, and do NOT assume today's AI capabilities stay frozen. Separate **institutional ratchets**—everyday shifts locked in by tort liability, multi-year contracts, or status competition even after models improve—from **brittle human patches** clinging to a jagged capability edge (such as trusting unedited voice, live speech, or clumsy defaults) that developing models are poised to overrun. Where author and blind-pricer odds diverge sharply, use the blind pricer's premortem to locate real institutional inertia. Follow the durable ratchets one or two hops forward into how ordinary people actually change how they bargain, spend, work, or deal with clerks, spouses, and neighbors. Commit cleanly to a sharp, arguable claim worth an intelligent reader's pushback, and name one concrete observable sign over the next 12–18 months that would confirm or break it.
{prior_block}
=== ENTRIES IN SCOPE ===
{corpus}
"""


def validate_synthesis(
    data: Dict[str, Any],
    valid_ids: set[str],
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

    if daily.DISALLOWED_HTML_RE.search(essay) or daily.MARKDOWN_IMG_RE.search(essay):
        errors.append("Disallowed HTML or markdown image found in essay")

    refs = list(book_prepare.ENTRY_REF_RE.finditer(essay))
    if len(refs) < 3:
        errors.append(f"Expected at least 3 inline entry cross-references, found {len(refs)}")
    distinct_targets = {m.group(2) for m in refs}
    bad_ids = sorted(distinct_targets - valid_ids)
    if bad_ids:
        errors.append(f"Unknown entry IDs referenced: {', '.join(bad_ids)}")
    if len(valid_ids) >= 10 and len(distinct_targets & valid_ids) >= len(valid_ids):
        errors.append(
            f"Roll-call inventory detected: cited all {len(valid_ids)} entries in scope; select the sharpest collisions instead"
        )

    return errors


def _invoke_agy(prompt: str, cfg: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    agy_bin = cfg.get("agy_bin", "agy")
    model = cfg.get("model", "gemini-4-neon-high")
    timeout_str = cfg.get("print_timeout", "10m")

    with tempfile.TemporaryDirectory(prefix="ai2027-monthly-") as tmpdir:
        schema_path = Path(tmpdir) / "synthesis-schema.json"
        schema_path.write_text(json.dumps(SYNTHESIS_SCHEMA, indent=2), encoding="utf-8")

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
        log.info("Running agy monthly synthesis (model=%s)...", model)
        proc = subprocess.run(
            cmd,
            cwd=tmpdir,
            env=daily._sanitized_env(),
            capture_output=True,
            text=True,
            timeout=660,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"agy exited {proc.returncode}: {(proc.stderr or proc.stdout)[-800:]}"
            )
        parsed, env = daily._extract_entry_json(proc.stdout)
        resolved = daily._extract_resolved_agy_model(env, model)
        return parsed, resolved


def _write_synthesis_md(
    out_path: Path,
    ym: str,
    data: Dict[str, Any],
    entries: List[Dict[str, Any]],
    include_calibration: bool,
    model: str,
    bakeoff_only: bool = False,
) -> None:
    essay = data["essay"].strip()
    wc = len(re.findall(r"\S+", book_prepare._strip_entry_links(essay)))
    model_label = daily._format_model_label(model)

    if bakeoff_only:
        fm = "\n".join([
            "---",
            f"title: {daily._yaml_quote(data['title'].strip())}",
            'subtitle: "Afterword · Ten Dispatches"',
            f"summary: {daily._yaml_quote(data['summary'].strip())}",
            f"word_count: {wc}",
            f'model: "{model}"',
            f'model_label: "{model_label}"',
            "---",
            "",
            essay,
            "",
        ])
    else:
        year_i, month_i = (int(p) for p in ym.split("-"))
        last_day = calendar.monthrange(year_i, month_i)[1]
        pub_date = f"{ym}-{last_day:02d}"
        month_label = f"{MONTH_NAMES[month_i]} {year_i}"
        short_month = dt.date(year_i, month_i, 1).strftime("%b")
        scope = f"{ym} + calibration" if include_calibration else ym
        fm = "\n".join([
            "---",
            f'month: "{ym}"',
            f'date: "{pub_date}"',
            f'dateline: "{month_label} · Monthly Synthesis"',
            f'short_date: "{short_month} synth."',
            f"title: {daily._yaml_quote(data['title'].strip())}",
            f"summary: {daily._yaml_quote(data['summary'].strip())}",
            f'scope: "{scope}"',
            f"entry_count: {len(entries)}",
            f"word_count: {wc}",
            f'model: "{model}"',
            f'model_label: "{model_label}"',
            "---",
            "",
            essay,
            "",
        ])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(fm, encoding="utf-8")


def _git_commit_and_push(out_path: Path, ym: str, title: str, cfg: Dict[str, Any]) -> None:
    git_cfg = cfg.get("git", {})
    if not git_cfg.get("auto_commit", False):
        return
    rel = str(out_path.relative_to(REPO_ROOT))
    subprocess.run(["git", "add", rel], cwd=str(REPO_ROOT), check=True)
    commit_env = dict(os.environ)
    if git_cfg.get("author_name"):
        commit_env["GIT_AUTHOR_NAME"] = git_cfg["author_name"]
        commit_env["GIT_COMMITTER_NAME"] = git_cfg["author_name"]
    if git_cfg.get("author_email"):
        commit_env["GIT_AUTHOR_EMAIL"] = git_cfg["author_email"]
        commit_env["GIT_COMMITTER_EMAIL"] = git_cfg["author_email"]
    subprocess.run(
        ["git", "commit", "-m", f"synthesis({ym}): {title}"],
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


def main() -> int:
    cfg = load_config()
    default_ym = _default_target_month(cfg.get("timezone", "America/Los_Angeles"))

    ap = argparse.ArgumentParser(description="Generate a closed-book monthly horizontal synthesis.")
    ap.add_argument("--month", default=default_ym, help="Target month in YYYY-MM format (default: current local month).")
    cal_grp = ap.add_mutually_exclusive_group()
    cal_grp.add_argument("--include-calibration", action="store_true", help="Include YYYY-bakeoff calibration dispatches.")
    cal_grp.add_argument("--no-calibration", action="store_true", help="Exclude calibration dispatches even for 2026-12.")
    cal_grp.add_argument("--bakeoff-only", action="store_true", help="Regenerate entries/YYYY-bakeoff/synthesis.md over the calibration dispatches only.")
    ap.add_argument("--min-words", type=int, default=340, help="Minimum essay word count (default: 340).")
    ap.add_argument("--max-words", type=int, default=620, help="Maximum essay word count (default: 620).")
    ap.add_argument("--dry-run", action="store_true", help="Print the assembled prompt and exit without calling the model.")
    ap.add_argument("--overwrite", action="store_true", help="Overwrite an existing synthesis file for this month.")
    ap.add_argument("--no-commit", action="store_true", help="Write file locally without git commit/push.")
    args = ap.parse_args()

    if not re.fullmatch(r"\d{4}-\d{2}", args.month):
        log.error("Invalid --month %r; expected YYYY-MM", args.month)
        return 2

    year_s = args.month.split("-")[0]
    include_cal = (not args.bakeoff_only) and (
        args.include_calibration or (args.month == "2026-12" and not args.no_calibration)
    )
    entries = _collect_entries(args.month, include_calibration=include_cal, bakeoff_only=args.bakeoff_only)
    if not entries:
        log.error("No entries found for %s (include_calibration=%s, bakeoff_only=%s)", args.month, include_cal, args.bakeoff_only)
        return 1

    out_path = (
        REPO_ROOT / "entries" / f"{year_s}-bakeoff" / "synthesis.md"
        if args.bakeoff_only
        else REPO_ROOT / "entries" / "syntheses" / f"{args.month}.md"
    )
    if out_path.exists() and not args.overwrite and not args.dry_run:
        log.error("%s already exists; pass --overwrite to replace.", out_path)
        return 1

    prompt = build_prompt(args.month, entries, include_cal, args.min_words, args.max_words, bakeoff_only=args.bakeoff_only)
    if args.dry_run:
        print(prompt)
        scope_desc = "bakeoff only" if args.bakeoff_only else ("including calibration" if include_cal else "month only")
        log.info(
            "Dry run complete: %d entries (%s), prompt ~%d words.",
            len(entries),
            scope_desc,
            len(re.findall(r"\S+", prompt)),
        )
        return 0

    data, model = _invoke_agy(prompt, cfg)
    valid_ids = {e["date"] for e in entries}
    errs = validate_synthesis(data, valid_ids, args.min_words, args.max_words)
    if errs:
        log.error("Validation failed: %s", "; ".join(errs))
        return 1

    _write_synthesis_md(out_path, args.month, data, entries, include_cal, model, bakeoff_only=args.bakeoff_only)
    log.info("Wrote synthesis -> %s", out_path)

    if not args.no_commit:
        _git_commit_and_push(out_path, args.month, data["title"].strip(), cfg)
        log.info("Committed and pushed %s", out_path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
