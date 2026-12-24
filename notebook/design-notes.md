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

---

## 4. Paradigm Shifts, Small Friction & Cross-Domain Sensing (Post-Calibration)

Notes for exploring how to surface early hints of **rule flips** and **states of exception** after watching the Dec 2026 baseline run—without narrowing the project's voice or range.

### What we're feeling for
- **Rule flips (polarity inversions):** Tacit social or economic assumptions reversing sign because AI collapses the cost of one side (e.g., `2026-12-21`: winning an AI off-switch turns *absence* of tech into the affluent credential). Often triggered when a remedy designed for the old rule accelerates the new one.
- **States of exception (small, weird friction):** Ad-hoc patches where normal rulebooks break on contact with AI—an insurance exclusion, a union contract clause, a court's standing certification rule, a boarding school reverting to oral exams, a bankruptcy court improvising chat-log privacy. Prioritize these quiet anomalies alongside (not behind) top-of-the-fold regulatory news.

### Prompting discipline: subtract as much as we add
- **Do not stack rules** onto `CHARTER.md` or `runner/daily.py`—every extra instruction narrows the search distribution and pushes the model toward box-checking or formulaic "Today's Rule Flip!" tics.
- **Swap and trim instead of bolting on:** When tuning after Dec 31, loosen wording that quietly biases toward big headlines (e.g., *"genuinely major"* in `CHARTER.md` §1) and trim instructions currently duplicated between `CHARTER.md` and `build_prompt` in `runner/daily.py` so the model has *more* breathing room, not less.
- **Calibration baseline first:** Leave the current prompt untouched through Dec 21–31; simply mark which entries spark that "a rule is about to flip" jolt vs. which feel merely well-reported, so any edit is grounded in real examples.

### Horizontal memory & closed-book monthly meta-analysis
- `notebook/threads.md` tracks single storylines *vertically* over time. Paradigm shifts more often appear *horizontally*—when unrelated domains (e.g., courts, schools, hiring) independently invent the same awkward workaround in the same month.
- **Closed-book guardrail:** Run a monthly synthesis strictly bounded to that month's ~30 entries—no web search, no pulling in outside threads, only citing dates and details already on the page. That constraint is what prevents grandiosity or punditry and keeps it grounded as a quiet cross-reference.
- **Signposting vs. trusting the reader (decide after Jan–Feb):** An almanac's understated strength can be dulled if an editor taps the reader on the shoulder every 30 pages to explain the theme. Start by saving monthly notes privately (e.g. `notebook/monthly/`) for January and February, read them alongside the entries, and only add a restrained 1–2 page intro after each Month Opener in `book/template.typ` if they genuinely sharpen the book rather than explaining the joke.

---

## 5. Multi-Model Rotation (Deferred Until Post-Calibration)

- Hold off on mixing models while fine-tuning the prompt and voice with `gemini-4-neon-high`.
- `/home/justing/.local/bin/claude` is already installed and signed in on `garage`.
- When ready, add a small provider dispatch (`agy` vs. `claude`) in `runner/daily.py`—preserving the isolated empty temp dir, `--json-schema`, web search, and sanitized env—plus a day-based rotation in `config.json` to alternate between Neon and Claude Opus 5.6.
- `model` and `model_label` are already wired into entry frontmatter, `meta/ledger.jsonl`, the daily email header, and the book's `Notes & Sources`, so alternating authors will show up cleanly without extra plumbing.

---

## 6. Year-End Proper Index & Site Cross-References (Deferred Until Year-End)

- As `Aside` is tightened to focus on genuine cross-entry callbacks, consider accumulating those cross-references on the site (e.g., bidirectional links between related entries) and building a proper back-of-book index (matching the `verbose-garbanzo` / `areyouelectronic` book projects) as 2027 finishes.
