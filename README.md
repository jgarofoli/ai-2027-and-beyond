# ai-2027-and-beyond

An AI-generated daily chronicle of how artificial intelligence is reshaping human society in 2027 — published as a [static website & RSS feed](https://jgarofoli.github.io/ai-2027-and-beyond/), a daily email, and a 6 × 9 inch Typst print book.

Each morning at 6:00 a.m. Pacific, an automated runner drafts a continuous essay with **Gemini 4 Neon (high)** pairing a concrete recent AI-and-society development with a specific historical precedent or contrast and a calibrated, testable forecast. Every draft is then audited independently by **Claude Opus 5.6 (medium)** across the essay body, footnote gloss, and endnotes (up to three scope-locked revision rounds, holding publication for human review if a critical issue remains unresolved) before being emailed via Resend and committed to the chronicle.

See [`CHARTER.md`](CHARTER.md) for editorial voice, word budgets, endnote rules, and security rules.

## Structure

- `entries/YYYY/YYYY-MM-DD.md` — One time-capsule file per day (continuous essay + forecast + endnotes).
- `entries/2026-bakeoff/` — Ten calibration dispatches + closed-book horizontal synthesis.
- `notebook/threads.md` — Ongoing storylines watched across the year.
- `notebook/echo-bank.md` — Banked historical analogies/contrasts for future days.
- `meta/ledger.jsonl` — Anti-repetition index + forecasts ledger.
- `meta/sources-directory.yaml` — Directory profiles for cited publications, wire services, courts, and institutions.
- `meta/fact-checks/` — Public cross-model verification logs.
- `runner/daily.py` — Isolated `agy` + `claude` daily runner, host-side validator, 3-round fact-check loop, and hold/alert handler.
- `runner/notify.py` — Daily Resend email sender and operational alert sender.
- `site/` — Hugo static site pipeline (with `justif` Knuth-Plass justification) deployed to GitHub Pages.
- `book/` — 6 × 9 US trade paperback Typst pipeline (matching `verbose-garbanzo` & `areyouelectronic`).
- `systemd/` — Daily 06:00 user timer units for `garage`.

## Quick Commands

```bash
# Preview today's prompt without invoking agy
python3 runner/daily.py --dry-run

# Generate today's entry without committing or emailing (calibration)
python3 runner/daily.py --no-commit --no-email --overwrite

# Build the Typst print PDF
./book/build.sh

# Build the Hugo static site
./site/build.sh
```

## Enable Daily Timer on `garage`

```bash
cp systemd/ai-2027-daily.service systemd/ai-2027-daily.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ai-2027-daily.timer
```
