# AGENTS.md — ai-2027-and-beyond

Working guide for agents editing or operating this repository.

## Project Overview

An AI-generated daily chronicle of how artificial intelligence is reshaping human society in 2027 (with a Dec 21–31, 2026 calibration run). Each morning at 06:00 Pacific, a systemd user timer on `garage` runs `runner/daily.py`, which:
1. Runs a **Morning Story Desk**: `agy -p` (`gemini-4-neon-high`) scouts 3 distinct candidate stories across different domains (drawing on live web search, curated RSS leads, and a rolling 96-hour runner-up queue in `meta/story-queue.json`); deterministic Python checks URL liveness and anti-repetition against `meta/ledger.jsonl`; and `claude` (Claude Opus 5.6, closed-slate) commissions **1** primary story (plus a backup pitch and at most 1 runner-up to bank into `meta/story-queue.json`).
2. Invokes `agy -p` in an isolated empty temp directory (`--sandbox`, `--json-schema entry-schema.json`) to research primary documents and draft the commissioned entry, then validates word budget, canonical `https://` sources with 1-sentence usage notes, optional Norton-style lexical gloss, and HTML/markdown hygiene (with 1 repair pass and backup-pitch fallback).
3. Runs an independent cross-model fact-check via `claude` (Claude Opus 5.6, medium effort) with live web search across the essay body, footnote gloss, and endnotes—looping up to 3 scope-locked revision rounds on critical issues, or holding publication in `logs/held/YYYY-MM-DD.json` with an alert email for human review (resolved via `.agents/skills/resolve-held-entry/SKILL.md`)—followed by a blind superforecaster pricing pass combined in log-odds.
4. Writes `entries/YYYY/YYYY-MM-DD.md`, archives the full Morning Desk + verification + pricing record under `meta/fact-checks/YYYY-MM-DD.json`, updates `meta/ledger.jsonl`, `meta/story-queue.json`, and `notebook/` (`threads.md`, `echo-bank.md`), emails the day's entry via Resend (`runner/notify.py`), and commits/pushes to git (which triggers the Hugo site build/deploy).

On every Sunday at 14:00 Pacific (alongside Sunday's 06:00 daily entry), a systemd timer runs `runner/sunday.py`, which takes one entry from the past seven days and runs a reproducible quantitative stress test: `agy` proposes 3 orthogonal study designs → `claude` Opus commissions 1 primary + 1 backup → `agy` researches empirical parameters and writes a seeded `model.py` → host Python AST-audits and executes `model.py` in an isolated sandbox and renders deterministic grayscale print & light/dark web SVGs (`runner/study_charts.py`) → `agy` drafts a 650–850 word essay grounded strictly in `results.json` → `claude` Opus runs a two-track cross-model peer review (code/math/anti-mathiness + empirical citations/prose fidelity, up to 3 rounds with preserved pre-revision snapshots or hold in `logs/held/sunday-YYYY-MM-DD.json`) → writes `entries/studies/YYYY-MM-DD.md` and `meta/sunday-studies/YYYY-MM-DD/` (`manifest.json` with SHA-256 hashes, `slate-and-commission.json`, `model.py`, `results.json`, `figure-print.svg`, `figure-web.svg`, `peer-review.json`, `peer-review.md`, `revisions/`), self-verifies via `runner/verify_study.py`, emails via Resend, and commits/pushes to git.

On the last day of each month at 18:00 Pacific, a third systemd timer runs `runner/monthly.py`, which runs a 3-step closed-book editorial desk (`agy` pitches 3 candidate briefs → `claude` Opus commissions 1, or rarely 2 under a strict 4-part orthogonality gate → `agy` drafts a context-isolated 700–900 word essay anchored in 2–4 focal entries) into `entries/essays/YYYY-MM[-2].md` and `meta/monthly-essays/YYYY-MM.json` (no web search; inline `[label](entry:<id>)` cross-references that render as hyperlinks on the site and clickable `(p. N)` page references in the print book) and commits/pushes it as a site/RSS post. For `2026-12` only, it includes both December daily entries and the ten calibration dispatches; from `2027-01` onward it covers that month's entries only.

At any time, `./book/build.sh` compiles `entries/YYYY/*.md` into a 6 × 9 inch US trade paperback PDF via Typst (`book/prepare.py` → `book/template.typ`), and `./site/build.sh` builds the Hugo static site (`site/prepare.py` → `site/public/`).

## Key Files

- `CHARTER.md` — Editorial voice (*Economist* style), plain news-chronicle titles, continuous essay format, word budgets, endnote & footnote gloss rules, and security rules.
- `STUDY_CHARTER.md` — Editorial, anti-mathiness, deterministic modeling, SVG chart template, and cross-model peer-review charter for weekly Sunday Studies.
- `entry-schema.json` — Strict JSON schema enforced on the daily LLM output (`essay`, `sources` 1–6 with `note`, `forecast`, `historical_note`, `calibration_note`, optional `extra_note` & `gloss`).
- `config.json` — Active drafting model (`gemini-4-neon-high`), Morning Story Desk, fact-check, blind forecast-pricing, Sunday Study, and Monthly Essay commissioning settings (`claude` Opus), word budgets, domain list, email/git settings, timezone (`America/Los_Angeles`).
- `runner/daily.py` — Morning Scout & Opus Commissioning desk, 96-hour runner-up queue manager, isolated `agy` & `claude` subprocess runners, redirect unwrapper, validator, 3-round fact-check mediator, Forecast Editor integration, blind forecast pricer, hold/alert handler, Markdown/ledger/notebook writer, git commit/push.
- `runner/forecast_editor.py` — Post-verification Forecast Editor (`claude` Opus closed-book tournament ensuring single-clause, everyday-person forecast framing + closed-book author recalibration when reframed).
- `runner/sunday.py`, `runner/study_sandbox.py`, `runner/study_charts.py`, `runner/verify_study.py` — Weekly Sunday Study pipeline, AST-guarded deterministic Python sandbox, zero-dependency deterministic SVG chart renderer (print grayscale + web light/dark), and zero-API public reproducibility verifier.
- `runner/monthly.py` — 3-step closed-book Monthly Essay generator (pitch slate → Opus commissioning → context-isolated drafting) writing `entries/essays/YYYY-MM[-2].md` and `meta/monthly-essays/YYYY-MM.json` with validated `entry:<id>` cross-references.
- `runner/notify.py` — Daily and Sunday Study HTML/plain-text Resend email renderer and operational alert sender.
- `book/prepare.py`, `book/template.typ`, `book/config.yaml` — Typst 6 × 9 print book pipeline.
- `site/prepare.py`, `site/layouts/`, `site/static/` — Hugo static site pipeline (uses `justif@0.10.0` for Knuth-Plass justification).
- `meta/ledger.jsonl` — Machine-readable anti-repetition index of covered topics, URLs, historical anchors, and forecasts.
- `meta/story-queue.json` — Rolling 96-hour queue of strong unpicked runner-up leads from the Morning Story Desk.
- `meta/sources-directory.yaml` — Directory metadata for every cited publication, wire service, court docket, and institution.
- `meta/fact-checks/` — Public Morning Desk pitch slates, cross-model verification logs, and blind forecast-pricing logs.
- `meta/sunday-studies/` — Public Sunday Study reproducibility bundles (`manifest.json`, `slate-and-commission.json`, `model.py`, `results.json`, `figure-print.svg`, `figure-web.svg`, `peer-review.json`, `peer-review.md`, `revisions/`).
- `meta/monthly-essays/` — Monthly Essay pitch slates, Opus commissioning decisions, and model provenance logs.
- `notebook/design-notes.md` — Running roadmap and calibration notes (year-end forecast review, Monthly Essay design, deferred multi-model rotation, year-end index, model/pipeline trajectory).
- `entries/updates/` — Manually triggered structured update posts logging model switches, editorial/charter revisions, skill additions, and pipeline upgrades (ingested into the Hugo stream and `/about/`).
- `.agents/skills/resolve-held-entry/SKILL.md` — Runbook for inspecting and resolving a held daily entry in `logs/held/YYYY-MM-DD.json` or held Sunday Study in `logs/held/sunday-YYYY-MM-DD.json`.
- `.agents/skills/publish-update/SKILL.md` — Runbook for drafting and publishing structured model, editorial, skill, and pipeline update posts in `entries/updates/`.

## Core Invariants

1. **Entries are time capsules:** Do not rewrite prose in existing `entries/YYYY/*.md` files unless the user explicitly asks (e.g., a deliberate backfill).
2. **Variable 1-page / 2-page print geometry:** Continuous essay prose targets **310–380 words** (`one_page`, hard bounds **270–410**) or **480–620 words** (`two_page`, hard bounds **420–680**) when legal, technical, or historical mechanics require full connective tissue.
3. **Norton-style footnote glosses:** Optional `gloss: { term, note }` (0 or 1 per entry, default empty; ≤ 18 words in charter, hard cap 22 words in validator). Stored in frontmatter as `gloss_term` / `gloss_note` when present, injected with `*` at render time in email, Hugo site, and Typst.
4. **Prompting discipline (subtract as much as you add):** Avoid stacking extra rules onto `CHARTER.md` or `runner/daily.py`. Prefer swapping or trimming existing wording so the model stays sharp rather than box-checking.
5. **Prompt-injection & secret hygiene:** Never pass `RESEND_*`, `GH_*`, `GITHUB_*`, `ANTHROPIC_*`, `OPENAI_*`, `AWS_*`, or `STRIPE_*` env vars to the LLM subprocess, and never let the LLM write directly to the repository.
6. **Commit messages explain "what" and "why":** Every git commit must include a concise subject line stating the main **what** of the change, followed by a short body explaining **why** the change was made (the motivation, tradeoff, or failure mode it addresses), not just a restatement of the diff.

## Common Commands

```bash
# Preview today's prompt without invoking the model
python3 runner/daily.py --dry-run

# Run a full sandboxed test into logs/test-runs/ without touching entries/, meta/, or notebook/
python3 runner/daily.py --test-only

# Generate today's entry locally without emailing or committing
python3 runner/daily.py --no-commit --no-email --overwrite

# Preview, test-run, or verify a weekly Sunday Study
python3 runner/sunday.py --date 2026-12-27 --dry-run
python3 runner/sunday.py --date 2026-12-27 --test-only
python3 runner/verify_study.py --all

# Preview or generate a closed-book Monthly Essay
python3 runner/monthly.py --month 2026-12 --dry-run
python3 runner/monthly.py --month 2026-12 --no-commit
python3 runner/monthly.py --month 2026-12 --bakeoff-only --overwrite --no-commit

# Build the Typst 6x9 print book PDF
./book/build.sh

# Build the Hugo static site
./site/build.sh
```

## Host Environment (`garage`)

- `agy` binary: `/home/justing/.local/bin/agy` (drafting via `gemini-4-neon-high`)
- `claude` binary: `/home/justing/.local/bin/claude` (active independent fact-checker via Claude Opus 5.6; drafting rotation deferred per `notebook/design-notes.md` §5)
- Systemd units: `systemd/ai-2027-daily.{service,timer}`, `systemd/ai-2027-sunday.{service,timer}`, and `systemd/ai-2027-monthly.{service,timer}` (installed in `~/.config/systemd/user/`).
- **Test-run HTML previews:** After running `python3 runner/daily.py --test-only` (which writes `logs/test-runs/<date>-<HHMMSS>/<date>.md`), render a standalone HTML preview styled with `site/static/style.css` (using `book/prepare.py` + `site/prepare.py`) and copy it to `/home/justing/public_html/ai-2027-and-beyond/test-<date>-<HHMMSS>.html` so Justin can inspect the rendered page in a browser.
