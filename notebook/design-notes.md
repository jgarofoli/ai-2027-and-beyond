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
  - Count of forecasts resolved in 2027 (and Brier score / hit rate if enough resolved—comparing author `forecast_odds_author`, blind pricer `forecast_odds_pricer`, and log-odds ensemble `forecast_odds_pct` side-by-side)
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
- **Closed-book guardrail & two-movement style:** Monthly essays stay strictly bounded to the chronicle's own entries—no web search, no pulling in outside threads, and no roll-call recaps. The first half tightly surfaces 2–3 cross-domain patterns and historical reversals/repeats; the second half does *not* recap forecast odds, instead following those seams into grounded, considered, occasionally witty second-order consequences for how everyday life and institutions noticeably change—aiming for an arguable claim worth an intelligent reader's pushback. Reference entries with `[label](entry:<id>)` so `site/prepare.py` emits clickable hyperlinks and `book/prepare.py` + `book/template.typ` emit clickable `(p. N)` print cross-references.
- **Rollout plan:**
  - **End of December 2026:** Generate a synthesis and publish it as a post on the site. For December 2026 only, include both the ~10 December daily entries and the 10 calibration dispatches (`entries/2026-bakeoff/`).
  - **January 2027 onward:** Monthly syntheses cover that month's entries only and publish to the site (style subject to revision after reviewing the calibration synthesis and end-of-December post).
- **Open design question (monthly vs. cumulative scope):** Decide after December–January whether successive 2027 syntheses should stay tightly focused on that single month or span progressively more of the year (allowing a slightly longer word budget if cumulative). Also decide whether they belong in the print book after each Month Opener in `book/template.typ` or remain web/back-matter essays.

---

## 5. Multi-Model Rotation (Deferred Until Post-Calibration)

- Hold off on mixing models while fine-tuning the prompt and voice with `gemini-4-neon-high`.
- `/home/justing/.local/bin/claude` is already installed and signed in on `garage`.
- When ready, add a small provider dispatch (`agy` vs. `claude`) in `runner/daily.py`—preserving the isolated empty temp dir, `--json-schema`, web search, and sanitized env—plus a day-based rotation in `config.json` to alternate between Neon and Claude Opus 5.6.
- `model` and `model_label` are already wired into entry frontmatter, `meta/ledger.jsonl`, the daily email header, and the book's `Notes & Sources`, so alternating authors will show up cleanly without extra plumbing.

---

## 6. Year-End Proper Index & Site Cross-References (Deferred Until Year-End)

- As `Aside` is tightened to focus on genuine cross-entry callbacks, consider accumulating those cross-references on the site (e.g., bidirectional links between related entries) and building a proper back-of-book index (matching the `verbose-garbanzo` / `areyouelectronic` book projects) as 2027 finishes.

---

## 7. Model & Pipeline Trajectory (Data Captured Now; Book Shape Deferred to Year-End)

Frontier models, editorial rules, and agent skills will inevitably evolve over 2027. Rather than baking model versions into static prose or committing to a single print layout early, the repository captures both **per-entry provenance** and **human-triggered update posts** as first-class data:

- **Per-entry resolved provenance:** `runner/daily.py` extracts the concrete resolved model IDs returned by both `agy` and `claude` (`modelUsage`) and records `model` / `model_label` (author), `fact_check_model` / `fact_check_model_label`, and `pricer_model` / `pricer_model_label` in entry frontmatter, `meta/ledger.jsonl`, and `meta/fact-checks/YYYY-MM-DD.json`. `Notes & Sources` surfaces the full role attribution across email, site, and print.
- **Structured update posts (`entries/updates/YYYY-MM-DD-<slug>.md`):** Manually triggered (via `.agents/skills/publish-update/SKILL.md` or hand-authored) to document model switches, editorial/charter adjustments, and skill/pipeline upgrades. Each file carries structured YAML frontmatter (`date`, `effective_from`, `kind`, `significance`, `authored_by`, `author_model_label`, `changes: [{role, from, to}]`, `summary`) plus a concise prose note—publishing into the Hugo stream/RSS and populating the live trajectory table on `/about/`. Tracking formally starts `2027-01-01` (with git history covering Dec 2026 development).
- **Deferred year-end book shape (leaning Option B):** At year's end, decide how to present the 2027 model & pipeline arc alongside other year-end analyses (forecast Brier scoring by model era, etc.)—likely keeping the 365 daily pages uninterrupted with quiet inline seam markers pointing `(p. N)` to a dedicated back-matter **Production Log / Model Trajectory** chapter (timeline table + collected update notes).

