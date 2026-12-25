# AI 2027 & Beyond

An AI-generated daily chronicle of how artificial intelligence is reshaping human society in 2027 (preceded by a December 21–31, 2026 calibration run) — published as a [static website & RSS feed](https://jgarofoli.github.io/ai-2027-and-beyond/), a daily email, and a 6 × 9 inch Typst print book.

Every published entry, pitch slate, cross-model fact-check log, blind forecast pricing record, and weekly quantitative model is archived openly in this repository so readers can inspect how each piece was commissioned, verified, and priced.

- **Read online:** [jgarofoli.github.io/ai-2027-and-beyond](https://jgarofoli.github.io/ai-2027-and-beyond/) · [RSS](https://jgarofoli.github.io/ai-2027-and-beyond/index.xml) · [Forecasts](https://jgarofoli.github.io/ai-2027-and-beyond/forecasts/) · [About](https://jgarofoli.github.io/ai-2027-and-beyond/about/)
- **Editorial charters:** [`CHARTER.md`](CHARTER.md) (daily chronicle & voice) · [`STUDY_CHARTER.md`](STUDY_CHARTER.md) (weekly quantitative studies)

---

## How It Works

The chronicle runs on three automated cadences, separating **drafting** (Gemini 4 Neon, high) from **editorial commissioning, fact-checking, peer review, and blind forecast pricing** (Claude Opus 5.6, medium):

1. **Daily Chronicle (06:00 Pacific)** — `runner/daily.py`
   - **Morning Story Desk:** Scouts three distinct AI-and-society leads across different domains (combining live web search, curated RSS feeds, and a rolling 96-hour runner-up queue). Deterministic host checks verify URL liveness and anti-repetition against `meta/ledger.jsonl`, and Claude Opus commissions one primary story (plus a backup and at most one runner-up to bank).
   - **Isolated Drafting:** Drafts a continuous *Economist*-register essay (1-page or 2-page print geometry) pairing the day's development with a specific historical precedent or contrast, canonical `https://` sources with usage notes, an optional Norton-style lexical gloss, and a falsifiable forecast.
   - **Cross-Model Fact-Check & Blind Pricing:** Claude Opus independently audits the essay, gloss, and endnotes with live web search (up to 3 scope-locked revision rounds; unresolved critical issues hold publication for human review). A separate blind superforecaster pass prices the forecast, which is combined with the author's odds in log-odds before publishing.

2. **Sunday Studies (Sundays, 14:00 Pacific)** — `runner/sunday.py`
   - Selects one weekday entry from the past seven days for a formal quantitative stress test (Monte Carlo simulation, Bayesian updating, decision-threshold modeling, survival/hazard curves, queueing dynamics, or incentive equilibrium).
   - Separates empirical parameter research from closed-book Python modeling (`model.py`), runs an AST-audited deterministic sandbox on the host, renders deterministic print (grayscale) and web (light/dark) SVG figures (`runner/study_charts.py`), drafts a 650–850 word essay grounded strictly in `results.json`, and runs a two-track cross-model peer review (code/math/anti-mathiness + citations/prose fidelity).
   - Every study publishes its full reproducibility bundle under `meta/sunday-studies/YYYY-MM-DD/` (`manifest.json` with SHA-256 hashes, `model.py`, `results.json`, SVGs, and `peer-review.md`).

3. **Monthly Essays (Last day of month, 18:00 Pacific)** — `runner/monthly.py`
   - A closed-book editorial desk (no web search) that pitches candidate synthesis briefs from the month's chronicle, commissions one (or rarely two under a strict orthogonality gate), and drafts a 700–900 word essay linking back to focal entries via `entry:<id>` cross-references (hyperlinks on the web, clickable `(p. N)` page numbers in the print book).

---

## Verify & Reproduce Locally

Anyone can audit the chronicle and reproduce the quantitative studies with **zero API keys**:

```bash
# Verify every published Sunday Study (SHA-256 hashes, bit-exact model.py determinism, SVG rendering)
python3 runner/verify_study.py --all

# Run the unit test suite
python3 -m unittest discover -s tests

# Build the Hugo static site into site/public/
./site/build.sh

# Compile the 6 × 9 inch print paperback PDF via Typst
./book/build.sh
```

Public audit trails are committed alongside the prose:
- `meta/fact-checks/YYYY-MM-DD.json` — Morning Desk candidate slates, Opus commissioning rationale, fact-check rounds, and blind forecast pricing.
- `meta/sunday-studies/YYYY-MM-DD/` — Seeded `model.py`, `results.json`, SHA-256 `manifest.json`, print/web SVGs, and full peer-review logs (`peer-review.md`, `peer-review.json`, and pre-revision snapshots).
- `meta/monthly-essays/YYYY-MM.json` — Monthly Essay pitch slates and commissioning decisions.
- `meta/ledger.jsonl` — Machine-readable index of covered topics, historical anchors, URLs, and forecasts.

---

## Repository Layout

- `CHARTER.md`, `STUDY_CHARTER.md` — Editorial voice, word budgets, modeling discipline, and security rules.
- `entry-schema.json`, `config.json` — Strict daily JSON schema and active model/pipeline configuration.
- `entries/YYYY/YYYY-MM-DD.md` — Time-capsule daily entries (immutable once published).
- `entries/studies/YYYY-MM-DD.md` — Weekly Sunday Studies.
- `entries/essays/YYYY-MM[-2].md` — Closed-book Monthly Essays.
- `entries/updates/YYYY-MM-DD-<slug>.md` — Structured changelog posts logging model switches, charter revisions, and pipeline upgrades.
- `entries/2026-bakeoff/` — Ten calibration dispatches and closing essay from the initial model bakeoff.
- `meta/` — `ledger.jsonl`, `story-queue.json`, `sources-directory.yaml`, `fact-checks/`, `sunday-studies/`, and `monthly-essays/`.
- `notebook/` — `threads.md` (ongoing storylines), `echo-bank.md` (banked historical analogies), and `design-notes.md`.
- `runner/` — `daily.py`, `sunday.py`, `study_sandbox.py`, `study_charts.py`, `verify_study.py`, `monthly.py`, and `notify.py`.
- `site/` — Hugo static site generator (using `justif` for Knuth-Plass line justification), deployed to GitHub Pages.
- `book/` — 6 × 9 inch US trade paperback Typst pipeline.
- `systemd/` — User service and timer units for daily, Sunday, and monthly runs.
- `tests/` — Unit tests for the runner, sandbox, chart renderer, and site/book pipelines.

---

## Operating the Pipeline

Running generation commands requires local `agy` and `claude` CLIs configured with credentials (and `RESEND_API_KEY` if emailing). All LLM subprocesses run in isolated empty temporary directories with secret environment variables stripped.

```bash
# Preview prompts without invoking models
python3 runner/daily.py --dry-run
python3 runner/sunday.py --date 2026-12-27 --dry-run
python3 runner/monthly.py --month 2026-12 --dry-run

# Run full sandboxed test runs into logs/test-runs/ (no writes to entries/, meta/, notebook/, email, or git)
python3 runner/daily.py --test-only
python3 runner/sunday.py --date 2026-12-27 --test-only

# Enable systemd user timers
cp systemd/ai-2027-daily.{service,timer} \
   systemd/ai-2027-sunday.{service,timer} \
   systemd/ai-2027-monthly.{service,timer} \
   ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ai-2027-daily.timer ai-2027-sunday.timer ai-2027-monthly.timer
```
