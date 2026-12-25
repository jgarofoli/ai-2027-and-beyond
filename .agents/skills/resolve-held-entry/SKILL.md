---
name: resolve-held-entry
description: >-
  Runbook for inspecting and resolving a daily entry held by the cross-model
  fact-check mediator in logs/held/YYYY-MM-DD.json. Use whenever the user asks
  to review, resolve, resume, approve, or abandon a held ai-2027-and-beyond entry.
---

# Resolve Held Entry (`ai-2027-and-beyond`)

When `runner/daily.py` exhausts its automated fact-check rounds (default: 3) and
still has at least one `critical` factual issue, it **holds** the entry instead
of publishing it—saving the full state to `logs/held/YYYY-MM-DD.json` and
sending an alert email.

## Procedure

### 1. Locate & Inspect the Held Bundle
1. List `logs/held/` (or open `logs/held/YYYY-MM-DD.json` for the date the user named).
2. Read the held JSON and present a concise triage brief to the user:
   - **Title, domain, word count, and round count** completed so far.
   - **Each unresolved `critical` issue** from the final round (`location`, `claim`, `finding`, `suggested_fix`).
   - **URL liveness results** if any cited source returned 404/error.
   - Any notable `minor` issues only if they affect credibility.

### 2. Assess Feasibility
Classify the hold into one of two cases and give the user a clear recommendation:
- **Feasible to resolve:** The story and premise are solid, and the remaining
  critical issue is either (a) a concrete factual/citation tweak Neon-high can
  fix with a short human nudge, or (b) a false positive caused by a paywall
  blocking Claude’s fetch tool.
- **Not feasible (abandon):** The underlying reporting is contradictory or
  unverifiable, the central premise collapsed under fact-checking, or the
  historical parallel does not hold up.

### 3. Execute the Chosen Exit Path (Wait for User Confirmation)

Present the concrete exit path(s) and wait for the user to choose before running
any publishing command:

1. **Continue & iterate (feasible with targeted fix):**
   Run additional revision + fact-check round(s), passing optional human
   editorial guidance via `--note`:
   ```bash
   python3 runner/daily.py --resume-held YYYY-MM-DD --max-fc-rounds 2 --note "<brief guidance>"
   ```
   If the resumed run passes fact-check, it automatically writes the entry,
   records `meta/fact-checks/YYYY-MM-DD.json`, emails, pushes to `main`, and
   removes `logs/held/YYYY-MM-DD.json`.

2. **Approve & publish as-is (manual override / paywall false positive):**
   Only when the user has verified the disputed claim and wants to publish the
   held draft without further edits:
   ```bash
   python3 runner/daily.py --approve-held YYYY-MM-DD
   ```
   Marks `fact_check: approved_override` in frontmatter and archives the full
   audit trail in `meta/fact-checks/YYYY-MM-DD.json`.

3. **Abandon & trigger a fresh run on a different story (not feasible):**
   Discards the held draft, excludes its `news_topic` for the fresh attempt, and
   generates a brand-new entry for that date from scratch:
   ```bash
   python3 runner/daily.py --abandon-held YYYY-MM-DD
   ```

### 4. Verify Cleanup
After the chosen command succeeds, confirm:
- `entries/YYYY/YYYY-MM-DD.md` and `meta/fact-checks/YYYY-MM-DD.json` exist.
- `logs/held/YYYY-MM-DD.json` has been removed.
- The commit was pushed to `origin/main` (triggering GitHub Pages & RSS).

---

## Held Sunday Studies (`logs/held/sunday-YYYY-MM-DD.json`)

When `runner/sunday.py` exhausts its cross-model peer-review rounds (default: 3) with unresolved `critical`/`major` math, code, empirical, or prose issues, it saves the full bundle to `logs/held/sunday-YYYY-MM-DD.json` and sends an alert email.

### Pre-Publication Visual Inspection (Required)
Before running `--approve-held` (or deciding what `--note` guidance to pass to `--resume-held`), **visually inspect the rendered `figure-web.svg` and `figure-print.svg`** (do not rely on `verify_study.py` alone):
- Check for **overlapping text** (reference-line labels, callout annotations, legend items, or curves colliding).
- Check for **truncated labels (`…`)** in the subtitle, legend, annotations, or footnote.
- Check that the **graphic story is clear at a glance** (curves are not squashed against one axis, and the visual takeaway matches the headline and verdict).
- If the graphic is cluttered or unclear, do **not** approve as-is — use `--resume-held` with `--note` specifying concrete chart fixes (shorter labels, fewer reference lines/annotations, tighter y-axis bounds, or a clearer template).

Follow the same triage workflow, then run the user's chosen exit command:

```bash
# Continue peer review & revision with optional guidance
python3 runner/sunday.py --resume-held YYYY-MM-DD --max-rounds 2 --note "<brief guidance>"

# Approve and publish as-is (marks peer_review: approved_override)
python3 runner/sunday.py --approve-held YYYY-MM-DD

# Discard held study and run fresh on the week's entries
python3 runner/sunday.py --abandon-held YYYY-MM-DD
```

After resolution, verify `entries/studies/YYYY-MM-DD.md`, `meta/sunday-studies/YYYY-MM-DD/`, and run `python3 runner/verify_study.py YYYY-MM-DD`.

