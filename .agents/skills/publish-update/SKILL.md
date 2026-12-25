---
name: publish-update
description: >-
  Draft and publish a structured pipeline, model, editorial, or skill update post
  in entries/updates/YYYY-MM-DD-<slug>.md for ai-2027-and-beyond. Use whenever the
  user asks to log or announce a model change, editorial charter revision, skill
  update, or pipeline upgrade—including retroactively after changes have landed.
---

# Publish Pipeline / Model Update (`ai-2027-and-beyond`)

Update posts document how the chronicle's models, editorial charter, skills, and
verification pipeline evolve over time. Each post lives in
`entries/updates/YYYY-MM-DD-<slug>.md`, appears chronologically in the Hugo site
stream and RSS feed, populates the **Active Models & Pipeline Trajectory** log
on `/about/`, and stores structured YAML metadata for year-end book analyses.

## Procedure

### 1. Gather What Changed
1. Check existing files in `entries/updates/` to find the date and commit scope
   of the most recent update post (or use the date/commit range the user named).
2. Inspect recent repo changes:
   ```bash
   git log --oneline -n 25
   ```
   Focus on substantive shifts across:
   - `config.json` (drafting, fact-checking, or forecast-pricing models/efforts/feeds)
   - `CHARTER.md` and `entry-schema.json` (voice, format, sourcing, forecast rules)
   - `runner/daily.py`, `runner/monthly.py`, `runner/notify.py` (pipeline mechanics)
   - `.agents/skills/` (new or modified operational skills)
   - `meta/ledger.jsonl` (check whether resolved `model`, `fact_check_model`, or
     `pricer_model` values shifted—including silent upstream alias upgrades!)
3. Note any extra rationale or qualitative observations the user supplied (why a
   model was switched, what changed in prose or calibration, etc.).

### 2. Draft `entries/updates/YYYY-MM-DD-<slug>.md`
Choose a clear filename using today's local Pacific publication date and a short
kebab-case slug (e.g., `entries/updates/2027-03-14-gemini-5-drafter.md`).

Use this YAML frontmatter contract:

```yaml
---
date: YYYY-MM-DD                  # Publication date on site & RSS
effective_from: YYYY-MM-DD        # First daily entry affected (may precede date if retroactive)
title: "Plain, declarative headline stating what changed"
kind: model-change                # model-change | editorial | skill | pipeline
significance: major               # major | minor (metadata for year-end book treatment)
authored_by: ai-assisted          # ai-assisted | human
author_model_label: "<Model>"     # Omit when authored_by is human
changes:
  - role: drafter                 # drafter | morning_editor | fact_checker | pricer | essayist | monthly_editor | charter | editorial | skill | pipeline | site | book
    from: "Previous state or model"   # Optional when adding a brand-new capability
    to: "New state or model"          # Or use `note: "..."` for non-A->B changes
summary: "One crisp sentence for the archive index and /about/ trajectory log."
---
```

**Writing guidelines:**
- Match the chronicle's dry, economical, matter-of-fact *Economist* register—no
  hype, no marketing superlatives, no AI-prose tics.
- Keep it concise: **120–260 words** (2–4 short paragraphs, or 1–2 brief
  paragraphs plus a compact bullet list when summarizing several upgrades).
- State concretely **what** changed, **why** it was changed, and **what readers
  should expect to see** (or link relevant daily entries with
  `[label](entry:YYYY-MM-DD)` where helpful).
- Do not fabricate metrics, benchmarks, or model behavior not grounded in git
  history, the ledger, or the user's notes.

### 3. Verify & Present Before Publishing
1. Run `./site/build.sh` to verify `site/prepare.py` parses the frontmatter
   cleanly and Hugo builds without errors.
2. Show the user the file path, structured `changes` block, and prose draft.
3. **Wait for the user's confirmation** before committing and pushing to
   `origin/main` (unless the user explicitly asked to commit/push right away).
   Once approved:
   ```bash
   git add entries/updates/YYYY-MM-DD-<slug>.md
   git commit -m "update(YYYY-MM-DD): <title>"
   git push origin main
   ```
