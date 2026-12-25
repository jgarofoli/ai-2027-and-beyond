# ai-2027-and-beyond

An AI-generated daily chronicle of how artificial intelligence is reshaping human society in 2027 — published as a [static website & RSS feed](https://jgarofoli.github.io/ai-2027-and-beyond/), a daily email, and a 6 × 9 inch Typst print book.

Each morning at 6:00 a.m. Pacific, an automated Morning Story Desk has **Gemini 4 Neon (high)** scout three verified AI-and-society leads across distinct domains alongside a rolling 96-hour runner-up queue, **Claude Opus 5.6 (medium)** commission the single sharpest story (and optionally bank one runner-up for a slower news day), and **Gemini 4 Neon (high)** draft a continuous essay pairing the development with a specific historical precedent or contrast and a calibrated forecast. Every draft is then audited independently by **Claude Opus 5.6 (medium)** across the essay body, footnote gloss, and endnotes (up to three scope-locked revision rounds, holding publication for human review if a critical issue remains unresolved) and blind-priced before being emailed via Resend and committed to the chronicle.

See [`CHARTER.md`](CHARTER.md) for editorial voice, word budgets, endnote rules, and security rules.

## Structure

- `entries/YYYY/YYYY-MM-DD.md` — One time-capsule file per day (continuous essay + forecast + endnotes).
- `entries/essays/YYYY-MM[-2].md` — Closed-book Monthly Essays published on the last evening of each month with inline `entry:<id>` cross-references.
- `entries/2026-bakeoff/` — Ten calibration dispatches + closed-book Closing Essay.
- `notebook/threads.md` — Ongoing storylines watched across the year.
- `notebook/echo-bank.md` — Banked historical analogies/contrasts for future days.
- `meta/ledger.jsonl` — Anti-repetition index + forecasts ledger.
- `meta/story-queue.json` — Rolling 96-hour runner-up queue of strong unpicked morning leads.
- `meta/sources-directory.yaml` — Directory profiles for cited publications, wire services, courts, and institutions.
- `meta/fact-checks/` — Public Morning Desk slates, cross-model verification logs, and blind forecast-pricing logs.
- `meta/monthly-essays/` — Monthly Essay pitch slates, Opus commissioning decisions, and model provenance logs.
- `runner/daily.py` — Morning Story Desk (Scout + URL gate + Opus Commissioning + 96h queue), isolated `agy` + `claude` daily runner, host-side validator, 3-round fact-check loop, blind forecast pricer, and hold/alert handler.
- `runner/monthly.py` — 3-step closed-book Monthly Essay generator (pitch slate → Opus commissioning → context-isolated drafting).
- `runner/notify.py` — Daily Resend email sender and operational alert sender.
- `site/` — Hugo static site pipeline (with `justif` Knuth-Plass justification) deployed to GitHub Pages.
- `book/` — 6 × 9 US trade paperback Typst pipeline (matching `verbose-garbanzo` & `areyouelectronic`).
- `systemd/` — Daily 06:00 and end-of-month 18:00 user timer units for `garage`.

## Quick Commands

```bash
# Preview today's prompt without invoking agy
python3 runner/daily.py --dry-run

# Run a full sandboxed test into logs/test-runs/ without touching entries/, meta/, or notebook/
python3 runner/daily.py --test-only

# Generate today's entry without committing or emailing (calibration)
python3 runner/daily.py --no-commit --no-email --overwrite

# Preview or generate a closed-book Monthly Essay
python3 runner/monthly.py --month 2026-12 --dry-run
python3 runner/monthly.py --month 2026-12 --no-commit
python3 runner/monthly.py --month 2026-12 --bakeoff-only --overwrite --no-commit

# Build the Typst print PDF
./book/build.sh

# Build the Hugo static site
./site/build.sh
```

## Enable Timers on `garage`

```bash
cp systemd/ai-2027-daily.service systemd/ai-2027-daily.timer \
   systemd/ai-2027-monthly.service systemd/ai-2027-monthly.timer \
   ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ai-2027-daily.timer ai-2027-monthly.timer
```
