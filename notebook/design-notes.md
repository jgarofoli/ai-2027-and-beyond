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

### Daily Morning Story Desk & 96-Hour Runner-Up Queue (`runner/daily.py` + `meta/story-queue.json`)
- **Strictly 1 entry per day, smoothed across feast-and-famine news cycles:** Rather than scouting and drafting in one monolithic call (which satisfices on the first prominent US headline), each morning separates **discovery/triage** from **deep research/writing**:
  1. **Morning Scout (`agy` / Neon with web search):** Pitches 3 distinct stories (`A`, `B`, `C`) across 3 different domains, weighing open search, curated RSS leads, and unexpired items in `meta/story-queue.json`.
  2. **Deterministic URL & ledger gate (host Python):** Unwraps redirects, checks HTTP liveness (`200`/`403` vs. `404`/dead), and rejects duplicate `news_topic`s or already-cited URLs before editorial review.
  3. **Commissioning Editor (`claude` Opus 5.6, closed-slate `--tools ""`):** Picks 1 primary story (plus a backup pitch) against the last 15 ledger rows—actively favoring concrete *"states of exception"* and geographic/trope diversity—gives a 1–3 sentence `commissioning_brief`, and optionally banks **at most 1** high-bar runner-up into `meta/story-queue.json` (96-hour TTL, max 4 items). The full morning slate is archived under `morning_desk` inside `meta/fact-checks/YYYY-MM-DD.json`.
  4. **Focused Drafting (`agy` / Neon):** Spends 100% of its search and writing budget on the commissioned story (with 1 in-place validation repair pass and automatic fallback to `backup_pitch` if primary drafting fails).

### Horizontal memory & closed-book Monthly Essay (`entries/essays/YYYY-MM[-2].md`)
- `notebook/threads.md` tracks single storylines *vertically* over time. Deeper structural binds more often appear *horizontally*—when two or three unrelated stories sit in the file together at month's end.
- **Editorial goal (depth over breadth):** Renamed from *"Monthly Synthesis"* to **Monthly Essay** (`Closing Essay` on the calibration chapter) so neither the reader nor the model expects a month-in-review digest. Each piece leaves 85–90% of the month on the cutting-room floor, develops **one sustained argument** across **2–4 focal entries** in **700–900 words** (hard bounds **640–960**, 5–7 continuous paragraphs ≈ a clean 2-page spread in the 6 × 9 print book), and avoids re-stuffing daily statistics into subordinate clauses—relying on `[label](entry:<id>)` cross-references (`site/prepare.py` hyperlinks and `book/template.typ` clickable `(p. N)` page links).
- **3-step closed-book editorial desk (`runner/monthly.py`):**
  1. **Pitch Slate (`agy` / Neon, sees full month):** Forbidden from writing essay prose yet; pitches **3 distinct, orthogonal candidate essays**, each anchored in 2–4 focal entries with one arguable thesis and the sharpest internal resistance in the file (a contrasting dispatch, wide author-vs.-pricer split, or developing capability shift).
  2. **Commissioning (`claude` Opus 5.6 closed-book, `--tools ""`):** Evaluates the 3 pitches on emergent leverage (`1 + 1 > 2`), real internal resistance, concrete specificity, and novelty vs. prior Monthly Essays. **Always commissions 1 essay**; may commission a **2nd essay** (`YYYY-MM-2.md`, hard cap 2) *only* under an ~80% single-essay prior when all four gates hold: (a) ≥ 18 entries in scope, (b) zero overlap in `focal_entries`, (c) orthogonal causal mechanism across different domains, and (d) perishability/regret test. Full slate and rationale are archived in `meta/monthly-essays/YYYY-MM.json`.
  3. **Context-Isolated Focused Drafting (`agy` / Neon):** Receives full text *only* for the 2–4 commissioned `focal_entries` (plus a 1-line title-only guardrail list of non-focal entries and strict validator enforcement that every focal entry—and *no* outside entry—is linked), physically preventing corpus bleed.
- **Rollout & next live check on `garage`:**
  - Regenerate the calibration closing essay (`entries/2026-bakeoff/essay.md`) on `garage` with `python3 runner/monthly.py --month 2026-12 --bakeoff-only --overwrite --no-commit` to inspect the 700–900 word single-argument pacing ahead of the Dec 31 `18:00` Pacific timer.
  - **End of December 2026 (`2026-12`):** Includes both the December daily entries and the 10 calibration dispatches (~21 entries total).
  - **January 2027 onward:** Covers that month's entries only and renders at the close of each month's chapter in both the site stream/RSS and the print book.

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

---

## 8. Early-2027 Editorial Watchlist (Logged 2027-01-02)

Patterns spotted in the first post-cutover reading pass that aren't frequent enough yet to warrant charter edits—watch over the next ~1–2 weeks of 2027 entries before deciding whether to touch `CHARTER.md`:

- **Grounding new or counterintuitive premises (2027-01-02, 2026-12-30):** When an entry hinges on a brand-new social behavior (e.g., teenagers seeking ongoing bot-persona companionship) or a counterintuitive institutional move (e.g., loss-making Chinese toy makers leasing $1bn of AI servers), check whether the essay supplies one crisp sentence of empirical baseline or underlying incentive rather than taking the premise as self-evident and jumping straight to rules or workarounds.
- **`FURTHER OUT` (`future.ripple`) — cultural shift vs. narrow workaround (2027-01-02):** `future.claim` is intentionally constrained to a countable everyday friction for blind pricing, which makes `future.ripple` the natural home for deeper cultural/norm shifts. On 2026-12-30 and 2026-12-31 `future.ripple` landed cleanly as a norm shift, whereas 2027-01-02 put mechanisms in *both* slots (age-gate UI + copy-paste catch-up notes) without engaging the cultural shift toward bot companionship. Watch whether `"or workarounds"` in `CHARTER.md` pulls `future.ripple` toward tactical tricks too often.

