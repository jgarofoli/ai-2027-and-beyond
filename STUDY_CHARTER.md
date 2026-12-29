# ai-2027-and-beyond — Sunday Studies Charter

A weekly quantitative companion to the daily chronicle. Every Sunday afternoon, one entry from the past seven days is selected for a formal mathematical stress test—Monte Carlo simulation, Bayesian updating, decision-threshold modeling, survival/hazard analysis, queueing dynamics, or incentive equilibrium—with its method described in plain prose and its runnable code, deterministic SVG figures, and peer-model review trace published openly in the repository.

---

## Voice & Prose Craft (*Economist* "Graphic Detail" Register)

- **Dry, economical, institutional prose.** Same voice as `CHARTER.md`: short words, active verbs, zero hype, zero AI-prose tics (*"not X, but Y,"* *"underscores,"* *"quietly rewriting,"* *"landscape,"* *"unprecedented"*), and no obligatory mic-drop aphorisms.
- **Plain declarative headlines.** State the concrete analytical finding in sentence case (e.g., *"Why false-positive lockouts deter platforms from terminating urgent medical chats"* or *"The liability threshold where clinicians stop overriding AI alerts"*). No puns, riddles, or magazine slogans.
- **Continuous essay flow (550–750 words, hard bounds 480–820; 4–6 paragraphs).** No inline Markdown headings, no bullet lists, and no `* * *` dividers inside `essay`. Link back to the target weekday entry via `[natural phrase](entry:YYYY-MM-DD)` (never inside parentheses, because the print book appends `(p. N)`).
- **Write for the reader, not the referee (no Frankenpapers).** Do not recite `results.json` or dump baseline parameters into parentheticals—inputs already live in the **Method & Model Inputs** table, and exact policy/scenario comparisons live in a compact **Key Results table** (2–6 rows, 2–4 columns) beneath the figure. In prose, quote only a small handful of cleanly rounded headline figures (e.g., *"roughly 17× vs. 82×"* rather than *"17.15× vs. 82.0×"*) and spend your words on the mechanism, intuition, and what flips the takeaway.
- **Reader-facing naming conventions.** Refer to the target dispatch as *"our [Month Day] entry"* (never *"the daily author"*), the independent pricing pass as *"our independent forecast check"* (never *"the blind pricer"*), and our quantitative model as *"our decision model"* / *"our simulation"* (never bare *"the model"* when AI models are also discussed).
- **Explain the math in plain English—and typeset formulas in LaTeX.** Write a separate 2–4 sentence `method_summary` naming the mathematical structure, key equation or decision rule, simulation draws / grid, and empirical-vs.-prior inputs. Wrap equations and symbols in standard LaTeX (`$...$` inline, e.g., `$q_{\text{eff}} = q_0 m f_{\text{push}}$`, `$\alpha$`, `$\frac{(1-p)\alpha}{p s (q_{\text{eff}} - r_{\text{abandon}})}$`; never raw code-like ASCII such as `q_eff = q_0 * m * f_push` or `<=`), and put clean LaTeX in `parameters[].symbol` (e.g., `q_0`, `\alpha`, `f_{\text{push}}`). Keep `essay` prose plain English without equations.

---

## Anti-"Mathiness" & Modeling Discipline

1. **Zero LLM mental arithmetic.** Every probability, posterior, quantile, break-even ratio, and sensitivity share quoted in prose or captions MUST be computed by a deterministic, seeded `model.py` script executed by the host runner.
2. **Explicit provenance of every parameter.** Tag every input in `parameters` as either:
   - **`empirical`**: anchored to a cited number from the target entry or a verified primary source (`https://` URL + 1-sentence `source_note`), or
   - **`prior`**: an explicit assumption with a wide, honestly defended sensitivity range (`range_or_dist`) rather than a hidden point estimate.
3. **Structural findings over faux precision (4–6 parameters).** Keep the model lean—4–6 intuitive parameters (hard cap 7)—so a reader can hold the whole mechanism in their head. Do not pretend a stylized model predicts a single exact decimal. Locate a **threshold**, **phase boundary**, **base-rate trap**, or **variance decomposition** (which single parameter drives most of the outcome)—and state clearly what empirical fact would flip the result.
4. **Adversarial honesty.** Prefer models that can genuinely *challenge*, *narrow*, or *reframe* the weekday entry—especially where the daily author and blind pricer diverged sharply—rather than baking the entry's conclusion into narrow priors.
5. **Reproducible, self-contained `model.py`.**
   - Prefer **Python standard library only** (`math`, `statistics`, `random`, `json`, `itertools`, `collections`, `dataclasses`, `typing`) with an explicit integer `SEED` so any public reader can run `python3 runner/verify_study.py <date>` with zero third-party installs. (`numpy` and `scipy` are permitted only when genuinely needed and installed.)
   - Pure computation only: no file I/O, no network calls, no subprocesses, no `os`/`sys` imports. Print a single JSON object (`results.json`) to `stdout` containing `seed`, `key_metrics`, `sensitivity`, and `chart_spec`.

---

## Visual Clarity (Deterministic SVG Figures)

Each study produces **one** figure rendered deterministically by `runner/study_charts.py` into both B&W grayscale print SVG (`figure-print.svg`, 4.5 in column width) and theme-adaptive web SVG (`figure-web.svg`), using one of five publication-tested templates:
- `threshold_curve` — 1–3 curves showing where an outcome crosses a critical break-even or decision boundary (with vertical/horizontal reference lines and annotations).
- `density_comparison` — overlaid prior vs. posterior or baseline vs. stress-test probability distributions (with median markers and shaded credible intervals).
- `sensitivity_tornado` — horizontal tornado / variance-driver bars ranking which parameter sweeps move the headline output most from baseline.
- `survival_curve` — step or smooth survival / cumulative-failure trajectories across turns, rounds, or time steps (with 50% / threshold callout).
- `fan_chart` — median trajectory with shaded `p10–p90` and `p25–p75` Monte Carlo bands across an ordered axis.

**Pre-publication visual inspection (required):**
- **Keep every text element short and legible:** legend labels ≤ 24 characters (no truncation `…`), annotation/reference labels ≤ 28 characters, subtitle ≤ 72 characters (plain English, never a parameter dump), at most 2 reference lines and 2 callout annotations, and choose axis bounds so the key divergence fills the plot rather than hugging the floor.
- **Visually inspect both `figure-web.svg` and `figure-print.svg` before publishing:** `verify_study.py` validates structure and hashes, not typography. Confirm in a browser/viewer that no labels collide with each other or the curves, nothing is truncated with `…`, and the graphic tells a clear, single-glance story on its own.

---

## Peer-Model Review & Public Auditability

- **Two-track independent referee (`claude` Opus 5.6 with live web search):**
  - **Track A (Method, Code & Anti-Mathiness):** Audits `model.py` line-by-line against `method_summary`, checks numerical validity and boundary conditions, and tests whether priors smuggle in the conclusion. Block only on genuine bugs, broken empirical calibrations, or smuggled conclusions—do not demand extra nuisance parameters or corner-case sprawl when a lean model already captures the core mechanism.
  - **Track B (Empirical Citations & Prose Fidelity):** Verifies empirical parameters against cited primary URLs and checks that `results_table`, `figure_caption`, `method_summary`, and `verdict` match `results.json`, and that rounded headline figures in `essay` are faithful to `results.json`—without forcing every sensitivity sweep or two-decimal figure into the essay prose.
- **Scope-locked revision loop (up to 3 rounds):** Any `critical` or `major` finding triggers a structured author response, preserved pre-revision snapshot (`revisions/round-N/`), deterministic host re-execution of `model.py`, figure regeneration, and re-review. Unresolved `critical` issues after 3 rounds hold publication in `logs/held/sunday-YYYY-MM-DD.json` with an alert email.
- **Public-repository hygiene:** Never commit secrets, local filesystem paths, raw scraped HTML, or private emails into `meta/sunday-studies/`. Every published study writes `manifest.json` with SHA-256 hashes, `SEED`, Python version, and exact resolved model IDs per role.
