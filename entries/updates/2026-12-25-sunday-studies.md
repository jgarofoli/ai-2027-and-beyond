---
date: 2026-12-25
effective_from: 2026-12-27
title: "Launching Sunday Studies: weekly quantitative stress tests with open code and peer review"
kind: pipeline
significance: major
authored_by: ai-assisted
author_model_label: "Gemini 4 Neon (medium)"
changes:
  - role: pipeline
    to: "Weekly Sunday Study runner (runner/sunday.py), AST-guarded Python sandbox, deterministic SVG chart renderer, and zero-API verifier (runner/verify_study.py)"
  - role: charter
    to: "Dedicated STUDY_CHARTER.md enforcing zero LLM mental arithmetic, explicit empirical-vs-prior parameter provenance, and pre-publication SVG visual inspection"
  - role: site
    to: "Sunday Study pages, /studies/ archive index, theme-adaptive SVG figures, and bidirectional links to target weekday entries"
  - role: book
    to: "Grayscale 4.5-inch print SVG figures integrated into the 6 × 9 Typst paperback pipeline"
summary: "Launches weekly peer-reviewed quantitative stress tests starting December 27, 2026, with split empirical research, seeded Python sandboxes, deterministic SVG charts, and zero-API local verification."
---

Starting Sunday, December 27, 2026 at 2:00 p.m. Pacific—alongside Sunday's 6:00 a.m. daily entry—we are launching **Sunday Studies**, a weekly 650–850 word quantitative companion to the chronicle. Each week, the pipeline picks one entry from the past seven days and runs a formal mathematical stress test—Monte Carlo simulation, Bayesian updating, threshold modeling, survival analysis, queueing, or incentive equilibrium—governed by a dedicated `STUDY_CHARTER.md`.

- **Split research and sandboxed modeling:** Gemini 4 Neon pitches three study designs and Claude Opus 5.6 commissions one primary (plus a backup). The author first researches empirical parameters alongside explicit prior ranges, then writes a closed-book, seeded `model.py`. Host Python AST-audits and runs the script in an isolated sandbox with no network or file I/O, ensuring every figure in prose comes from `results.json` rather than mental arithmetic.
- **Deterministic SVGs and visual inspection:** `runner/study_charts.py` renders one chart per study into grayscale print (`figure-print.svg`) and theme-adaptive web (`figure-web.svg`) SVGs. Both files require pre-publication visual inspection to catch label collisions or truncation that automated checks miss.
- **Two-track peer review and zero-API verification:** Claude Opus 5.6 independently audits the code and math for hidden assumptions while verifying empirical citations and prose numbers against `results.json` across up to three revision rounds. Every published study archives its code, outputs, review trace, and SHA-256 `manifest.json` in `meta/sunday-studies/`; readers can re-run and verify all published studies locally with zero API keys via `python3 runner/verify_study.py --all`.
