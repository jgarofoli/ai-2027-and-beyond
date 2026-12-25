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

## 3. Year-End Mark-to-Market Forecast Re-Pricing (Dec 2027 / Jan 2028)

Everyday behavioral, commercial, and norm shifts live on a multi-year clock (`2028`–`2031`), so the goal at year's end is **mark-to-market movement**, not forcing artificial 2027 binary deadlines: how likely did a concrete shift look on the morning it was written versus up to a year later, after months of uneven capability jumps, court rulings, and market adaptations?

**Design principle:** Keep every daily page untouched as a **true time capsule** of what we thought on that morning. Do the year-end reckoning in the back matter:

- Add an optional `meta/forecast-review-2027.yaml` (generated via a year-end blind re-pricing pass using the same superforecaster protocol + Justin's edits before printing), keyed by `date`:
  - `status`: `risen` | `fallen` | `unchanged` | `mooted_by_capability_shift` | `resolved_yes` | `resolved_no`
  - `revised_odds_pct`: re-priced probability as of Jan 2028
  - `delta_pp`: signed shift (`revised_odds_pct - forecast_odds_pct`)
  - `note`: 1-line year-end update naming the specific evidence, habit shift, or capability jump that moved the odds
- Extend `book/prepare.py` + `book/template.typ` so **Appendix: Forecasts** shows:
  - `Date | Forecast | Horizon | Initial (Author / Pricer → Combined) | Jan 2028 Re-Priced (Δ) | Pg.`
- Add a brief **Year-End Calibration Note** at the top of *Appendix: Forecasts*:
  - Biggest upward and downward odds swings across 2027 (and whether initial Author-vs-Pricer divergences predicted which bets moved most)
  - Early workarounds that got overrun by developing capabilities versus institutional ratchets that hardened
  - Initial odds distribution across the year (checking for clustering or retro-luxury over-betting)

---

## 4. Paradigm Shifts, Small Friction & Cross-Domain Sensing (Post-Calibration)

Notes for exploring how to surface early hints of **rule flips** and **states of exception** as jagged, developing intelligence hits everyday institutions—without narrowing the project's voice or range.

### What we're feeling for
- **Rule flips (polarity inversions) & competing equilibria:** Tacit social or economic assumptions reversing sign when AI collapses the cost of one side—weighed honestly against counter-equilibria where elites adopt automation first, households quietly capitulate for convenience, or a developing capability jump erases today's workaround.
- **States of exception (small, weird friction):** Ad-hoc patches where normal rulebooks break on contact with AI—an insurance exclusion, a union contract clause, a court's standing certification rule, a school reverting to oral exams, a bankruptcy court improvising chat-log privacy. Prioritize these quiet anomalies alongside (not behind) top-of-the-fold regulatory news, and when starting from a technical demonstration, follow it out of the lab into ordinary human behavior.

### Prompting discipline: subtract as much as we add
- **Do not stack rules** onto `CHARTER.md` or `runner/daily.py`—every extra instruction narrows the search distribution and pushes the model toward box-checking or formulaic tics.
- **Swap and trim instead of bolting on:** Keep instructions lean and avoid duplicating `CHARTER.md` inside `build_prompt` so the model retains breathing room.

### Horizontal memory & closed-book monthly meta-analysis
- `notebook/threads.md` tracks single storylines *vertically* over time. Paradigm shifts more often appear *horizontally*—when unrelated domains (courts, banks, schools, grids) collide inside the same household or workplace.
- **Closed-book guardrail & collisions/jaggedness structure:** Monthly essays stay strictly bounded to the chronicle's own entries—no web search, no 30-entry roll calls, and no meta-paragraphs grading the month's historical analogies. The first movement selects 4–7 entries whose pressures collide (including at least one dispatch that cuts against the rest); the second movement separates **durable institutional ratchets** (locked in by liability, contracts, or status sorting) from **brittle human stopgaps** poised to be overrun as jagged capabilities develop, using the blind pricer's premortems on wide splits and feeding prior months' syntheses forward so 12–18 month hinges are tested rather than repeated. Reference entries with `[label](entry:<id>)` so `site/prepare.py` emits clickable hyperlinks and `book/prepare.py` + `book/template.typ` emit clickable `(p. N)` print cross-references.
- **Rollout plan:**
  - **End of December 2026:** Generate a synthesis and publish it as a post on the site. For December 2026 only, include both the ~10 December daily entries and the 10 calibration dispatches (`entries/2026-bakeoff/`).
  - **January 2027 onward:** Monthly syntheses cover that month's entries only and publish to the site (style subject to revision after reviewing the calibration synthesis and end-of-December post).
- **Open design question (monthly vs. cumulative scope):** Decide after December–January whether successive 2027 syntheses should stay tightly focused on that single month or span progressively more of the year (allowing a slightly longer word budget if cumulative). Also decide whether they belong in the print book after each Month Opener in `book/template.typ` or remain web/back-matter essays.

#### TODO (Pickup Thread Before Dec 31 `18:00` Monthly Timer): Fix the "Breathless Tour" in Monthly Synthesis
- **Current status (Dec 24 evening):** Still unsatisfied with `entries/2026-bakeoff/synthesis.md`. Cutting citations from 10/10 dispatches (`8679e41`, *"When smooth surfaces stop being trusted"*) down to 7/10 dispatches and adding ratchets-vs.-stopgaps fixed the literary meta-commentary, **but the essay still crams too many stories together into a breathless tour** rather than reading like a composed *Economist* column.
- **Why it still feels crammed (root causes in `runner/monthly.py` to fix next session):**
  1. **Citation density vs. word budget (`4–7` entries in ~540 words = a new case every ~2 sentences):** Even 7 entries forces clause-stacked listicle sentences (`Depositors meet [A]..., data-center load drove [B]..., policing divides in [C]...`). A real column needs **one central argument** built around **2–3 focal entries examined closely** (plus at most 1 contrasting entry), leaving most of the month's dispatches uncited. (Also lower `validate_synthesis` minimum links from `3` to `2` if needed.)
  2. **Re-stuffing headline numbers into subordinate clauses:** Feeding full entry bodies + metadata tempts the model to pack statistics (`16.3-gigawatt`, `829-acre`, `128,193 citations`) into passing clauses, increasing density without adding insight.
  3. **Too many required analytical moves in 5 paragraphs:** Asking ~500 words to simultaneously cover cross-domain collisions, an internal counter-current, jagged-edge stopgaps, institutional ratchets, pricer premortems, and a 12–18 month falsifiable hinge turns every paragraph into a checklist. Subtract required moves (or let the author choose *one* sharp lens per month) so a single argument has room to breathe.
- **How to test next session:** Compare `git show 8679e41:entries/2026-bakeoff/synthesis.md` vs. current `entries/2026-bakeoff/synthesis.md`, trim `runner/monthly.py`'s prompt and citation target, and iterate with `python3 runner/monthly.py --month 2026-12 --bakeoff-only --overwrite --no-commit` (and a test run on `--month 2026-12`) ahead of the Dec 31 `18:00` Pacific timer.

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

