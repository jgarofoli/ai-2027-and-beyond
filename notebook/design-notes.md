# Design Notes & Future Work

Running notes for the Dec 2026 calibration week and the year-end 2027 print book.

---

## 1. Dec 2026 Calibration Week (Dec 21–31, 2026)

What to watch as the 06:00 Pacific timer runs over the next 10 days:
- **Prose & voice:** Does the *Economist*-style charter keep entries dry, concrete, and free of AI-prose tics?
- **Part 3 bite:** Are forecasts consistently about human stakes, norms, class splits, and lived behavior (not sliding back into *"X states pass law Y"*)?
- **Odds spread:** Are `forecast_odds_pct` values genuinely varied across `15–75%`, or clustering around `65%`?
- **1-page geometry:** Compile `./book/build.sh` after ~5–10 days and verify every single entry stays on 1 page.
- **Notebook hygiene:** Verify `notebook/threads.md` stays useful and `notebook/echo-bank.md` only banks pre-2020 historical precedents.

---

## 2. Jan 1, 2027 Cutover

- Entries automatically start writing to `entries/2027/2027-01-01.md` on Jan 1.
- Update `book/config.yaml` from `year: 2026` to `year: 2027` (and update `subtitle` / `version_suffix`).
- Decide whether to keep Dec 2026 entries in `meta/ledger.jsonl` (handy so early Jan 2027 doesn't repeat late-Dec topics/anchors) while excluding `2026-*` from the 2027 book build (already automatic via `entries/2027/`).

---

## 3. Year-End Forecast Resolution & Re-Pricing (Dec 2027 / Jan 2028)

Predictions made in January 2027 may look very different by January 2028—even long-horizon bets (`By 2030`) will have shifted dramatically in odds or already resolved.

**Design principle:** Keep every daily page untouched as a **true time capsule** of what we thought on that morning. Do the year-end reckoning in the back matter:

- Add an optional `meta/forecast-review-2027.yaml` (generated via a year-end review pass + Justin's edits before printing), keyed by `date`:
  - `status`: `resolved_yes` | `resolved_no` | `shifted` | `unchanged` | `too_early`
  - `revised_odds_pct`: updated probability as of Dec 31, 2027 (optional)
  - `note`: 1-line year-end update explaining what changed in 2027
- Extend `book/prepare.py` + `book/template.typ` so **Appendix: Forecasts** shows:
  - `Date | Forecast | Horizon | Initial Odds | Dec 2027 Status / Revised | Pg.`
- Add a brief **Year-End Calibration Note** at the top of *Appendix: Forecasts*:
  - Count of forecasts resolved in 2027 (and Brier score / hit rate if enough resolved)
  - Biggest upward/downward odds swings from Jan–Dec 2027
  - Odds distribution across the year (checking for overconfidence or clustering)
