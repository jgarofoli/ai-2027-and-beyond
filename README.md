# ai-2027-and-beyond

A page-a-day chronicle of how artificial intelligence is reshaping human society in 2027.

Each morning, a daily runner researches one concrete AI-and-society shift from the news, pairs it with a specific historical precedent or contrast, and makes one calibrated, testable forecast — emailing the day's page via Resend and appending it to a 6 × 9 inch Typst print book.

See [`CHARTER.md`](CHARTER.md) for editorial voice, word budgets, and security rules.

## Structure

- `entries/YYYY/YYYY-MM-DD.md` — One file per day (3-part page + endnotes).
- `notebook/threads.md` — Ongoing storylines watched across the year.
- `notebook/echo-bank.md` — Banked historical analogies/contrasts for future days.
- `meta/ledger.jsonl` — Anti-repetition index + year-end forecasts table.
- `runner/daily.py` — Isolated `agy -p` daily runner + strict host-side validation.
- `runner/notify.py` — Daily Resend email sender (full 3-part page + endnotes).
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
```

## Enable Daily Timer on `garage`

```bash
cp systemd/ai-2027-daily.service systemd/ai-2027-daily.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ai-2027-daily.timer
```
