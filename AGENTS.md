# AGENTS.md — ai-2027-and-beyond

Working guide for agents editing or operating this repository.

## Project Overview

A page-a-day chronicle of how artificial intelligence is reshaping human society in 2027 (with a Dec 21–31, 2026 calibration run). Each morning at 06:00 Pacific, a systemd user timer on `garage` runs `runner/daily.py`, which:
1. Invokes `agy -p` inside an isolated empty temp directory with `--sandbox` and `--json-schema entry-schema.json`.
2. Validates the returned JSON (word budget, anti-repetition against `meta/ledger.jsonl`, canonical `https://` sources, optional Norton-style lexical gloss, HTML/markdown hygiene).
3. Writes `entries/YYYY/YYYY-MM-DD.md`, updates `meta/ledger.jsonl` and `notebook/` (`threads.md`, `echo-bank.md`), emails the day's page via Resend (`runner/notify.py`), and commits/pushes to git.

At year's end (or any time during calibration), `./book/build.sh` compiles `entries/YYYY/*.md` into a 6 × 9 inch US trade paperback PDF via Typst (`book/prepare.py` → `book/template.typ`).

## Key Files

- `CHARTER.md` — Editorial voice (*Economist* style), 3-part movement (`Present`, `Past`, `Future`), word budgets, footnote gloss rules, and security rules.
- `entry-schema.json` — Strict JSON schema enforced on the daily LLM output.
- `config.json` — Active model (`gemini-4-neon-high`), word budget, domain list, email/git settings, timezone (`America/Los_Angeles`).
- `runner/daily.py` — Prompt builder, isolated `agy` subprocess runner, redirect unwrapper, validator, Markdown/ledger/notebook writer, git commit/push.
- `runner/notify.py` — Daily HTML/plain-text Resend email renderer and operational alert sender.
- `book/prepare.py` & `book/template.typ` — Typst 6 × 9 page-a-day print book pipeline.
- `book/config.yaml` — Year, title, subtitle, and version suffix for the PDF build.
- `notebook/design-notes.md` — Running roadmap and calibration notes (year-end forecast review, monthly synthesis, deferred Claude Opus 5.6 rotation).
- `meta/ledger.jsonl` — Machine-readable anti-repetition index of covered topics, URLs, historical anchors, and forecasts.

## Core Invariants

1. **Entries are time capsules:** Do not rewrite prose in existing `entries/YYYY/*.md` files unless the user explicitly asks (e.g., a deliberate backfill).
2. **1-page print geometry:** Total prose across `present.text + past.text + future.claim + future.text` targets **295–340 words** (hard bounds **260–360**). Every daily entry must fit cleanly on a single 6 × 9 page.
3. **Norton-style footnote glosses:** Optional `gloss: { term, note }` (0 or 1 per entry, default empty; ≤ 18 words in charter, hard cap 22 words in validator). Stored in frontmatter as `gloss_term` / `gloss_note` when present, injected with `*` at render time in both email and Typst.
4. **Prompting discipline (subtract as much as you add):** Avoid stacking extra rules onto `CHARTER.md` or `runner/daily.py`. Prefer swapping or trimming existing wording so the model stays sharp rather than box-checking.
5. **Prompt-injection & secret hygiene:** Never pass `RESEND_*`, `GH_*`, `GITHUB_*`, `ANTHROPIC_*`, `OPENAI_*`, `AWS_*`, or `STRIPE_*` env vars to the LLM subprocess, and never let the LLM write directly to the repository.

## Common Commands

```bash
# Preview today's prompt without invoking the model
python3 runner/daily.py --dry-run

# Generate today's entry locally without emailing or committing
python3 runner/daily.py --no-commit --no-email --overwrite

# Build the Typst 6x9 print book PDF
./book/build.sh
```

## Host Environment (`garage`)

- `agy` binary: `/home/justing/.local/bin/agy`
- `claude` binary: `/home/justing/.local/bin/claude` (installed and signed in; rotation deferred per `notebook/design-notes.md` §5)
- Systemd units: `systemd/ai-2027-daily.service` and `systemd/ai-2027-daily.timer` (installed in `~/.config/systemd/user/`).
