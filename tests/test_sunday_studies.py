#!/usr/bin/env python3
"""Automated verification tests for the Sunday Studies pipeline."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from runner import notify, sunday  # noqa: E402
from runner.study_charts import render_chart_svg, validate_chart_spec  # noqa: E402
from runner.study_sandbox import (  # noqa: E402
    run_model_sandboxed,
    sanitize_public_text,
    validate_model_ast,
)
from runner.verify_study import verify_study_dir  # noqa: E402

SAMPLE_MODEL_PY = """
import json
import math
import random

SEED = 20261227
rng = random.Random(SEED)

# Stylized decision-threshold model inspired by Dec 25 medical sycophancy entry
# Computes false-positive lockout ratio across classifier specificity values
spec_grid = [0.90, 0.94, 0.97, 0.985, 0.995]
prevalence = 0.008  # 0.8% true emergency base rate among symptom chats
sensitivity = 0.92
ratios = []
for sp in spec_grid:
    fp_rate = 1.0 - sp
    fp_per_tp = (fp_rate * (1.0 - prevalence)) / (sensitivity * prevalence)
    ratios.append(round(fp_per_tp, 2))

# Quick Monte Carlo over uncertain prevalence & specificity
draws = []
for _ in range(4000):
    prev_i = max(0.001, rng.gauss(0.008, 0.003))
    sp_i = min(0.998, max(0.90, rng.gauss(0.97, 0.015)))
    draws.append(((1.0 - sp_i) * (1.0 - prev_i)) / (sensitivity * prev_i))
draws.sort()
p10 = round(draws[int(0.10 * len(draws))], 2)
p50 = round(draws[int(0.50 * len(draws))], 2)
p90 = round(draws[int(0.90 * len(draws))], 2)

out = {
    "seed": SEED,
    "key_metrics": {
        "baseline_fp_per_tp": ratios[2],
        "mc_p10": p10,
        "mc_p50": p50,
        "mc_p90": p90,
    },
    "quantiles": {"p10": p10, "p50": p50, "p90": p90},
    "sensitivity": [
        {"parameter": "specificity", "low_input": 0.94, "high_input": 0.995, "low_output": ratios[1], "high_output": ratios[4], "swing": round(abs(ratios[1] - ratios[4]), 2)},
        {"parameter": "prevalence", "low_input": 0.003, "high_input": 0.02, "low_output": 10.84, "high_output": 1.60, "swing": 9.24},
    ],
    "chart_spec": {
        "type": "threshold_curve",
        "title": "False-positive lockouts per true emergency caught",
        "subtitle": "At 0.8% emergency prevalence and 92% recall across classifier specificity",
        "x_label": "Classifier specificity",
        "y_label": "False lockouts per true emergency",
        "x_fmt": "pct",
        "y_fmt": "ratio",
        "series": [
            {"label": "0.8% prevalence (baseline)", "x": spec_grid, "y": ratios}
        ],
        "hlines": [{"y": 2.0, "label": "2:1 UX tolerance threshold"}],
        "annotations": [{"x": 0.97, "y": ratios[2], "label": f"97% spec: {ratios[2]}x"}],
        "source_note": "Deterministic model.py (seed 20261227); synthetic test fixture.",
    },
}
print(json.dumps(out))
"""


class TestSundayStudies(unittest.TestCase):
    def test_ast_sandbox_blocks_unsafe_code(self) -> None:
        unsafe_snippets = [
            "import os\nos.system('echo hi')",
            "import subprocess\nsubprocess.run(['ls'])",
            "open('/etc/passwd').read()",
            "eval('1+1')",
            "x = ().__class__.__bases__[0].__subclasses__()",
            "from urllib.request import urlopen",
        ]
        for snippet in unsafe_snippets:
            errs = validate_model_ast(snippet)
            self.assertTrue(errs, f"Expected AST validator to reject: {snippet}")

    def test_ast_and_deterministic_execution(self) -> None:
        self.assertEqual(validate_model_ast(SAMPLE_MODEL_PY), [])
        results, meta = run_model_sandboxed(SAMPLE_MODEL_PY, timeout_sec=15, verify_determinism=True)
        self.assertTrue(meta["deterministic"])
        self.assertEqual(results["seed"], 20261227)
        self.assertGreater(results["key_metrics"]["mc_p90"], results["key_metrics"]["mc_p10"])

    def test_nondeterminism_is_rejected(self) -> None:
        nondet = (
            "import json, random\n"
            "r = random.SystemRandom().random()\n"
            "print(json.dumps({'seed': 1, 'key_metrics': {'r': r}, "
            "'sensitivity': [{'a': 1}, {'a': 2}], 'chart_spec': {'type': 'threshold_curve'}}))\n"
        )
        with self.assertRaises(ValueError):
            run_model_sandboxed(nondet, timeout_sec=10, verify_determinism=True)

    def test_all_five_svg_chart_templates_valid_and_deterministic(self) -> None:
        specs = [
            {
                "type": "threshold_curve",
                "title": "Threshold Curve Test",
                "subtitle": "Linear sweep",
                "x_label": "Penalty ratio",
                "y_label": "Override probability",
                "x_fmt": "ratio",
                "y_fmt": "pct",
                "series": [
                    {"label": "High PPV", "x": [1, 2, 5, 10, 20], "y": [0.8, 0.65, 0.4, 0.2, 0.08]},
                    {"label": "Low PPV", "x": [1, 2, 5, 10, 20], "y": [0.95, 0.88, 0.7, 0.45, 0.25]},
                ],
                "hlines": [{"y": 0.5, "label": "50% tipping point"}],
                "vlines": [{"x": 5, "label": "5x ratio"}],
                "annotations": [{"x": 5, "y": 0.4, "label": "Crosses below 50%"}],
                "source_note": "Unit test fixture.",
            },
            {
                "type": "density_comparison",
                "title": "Prior vs Posterior Density",
                "subtitle": "Bayesian update",
                "x_label": "Probability",
                "y_label": "Density",
                "x_fmt": "pct",
                "series": [
                    {"label": "Prior", "x": [0.1, 0.2, 0.3, 0.4, 0.5], "y": [1.0, 2.2, 2.5, 1.8, 0.8], "median": 0.28},
                    {"label": "Posterior", "x": [0.1, 0.2, 0.3, 0.4, 0.5], "y": [0.4, 1.1, 2.0, 3.2, 1.5], "median": 0.39},
                ],
                "source_note": "Unit test fixture.",
            },
            {
                "type": "sensitivity_tornado",
                "title": "Sensitivity Tornado",
                "subtitle": "Swing around baseline",
                "x_label": "Expected false lockouts",
                "x_fmt": "ratio",
                "baseline": 4.0,
                "bars": [
                    {"label": "Classifier specificity", "low": 0.7, "high": 8.1},
                    {"label": "Emergency prevalence", "low": 1.6, "high": 10.8},
                    {"label": "Model recall", "low": 3.5, "high": 4.6},
                ],
                "source_note": "Unit test fixture.",
            },
            {
                "type": "survival_curve",
                "title": "Safe-Advice Survival by Turn",
                "subtitle": "Under patient resistance",
                "x_label": "Conversation turn",
                "y_label": "Share remaining safe",
                "y_fmt": "pct",
                "step": True,
                "series": [
                    {"label": "Raw API models", "x": [1, 2, 3, 4, 5, 6], "y": [0.956, 0.78, 0.62, 0.50, 0.31, 0.174]},
                ],
                "hlines": [{"y": 0.5, "label": "50% failure mark"}],
                "source_note": "Unit test fixture.",
            },
            {
                "type": "fan_chart",
                "title": "Queue Backlog Fan Chart",
                "subtitle": "Monte Carlo quantiles",
                "x_label": "Submission multiplier",
                "y_label": "Audit delay (days)",
                "x_fmt": "ratio",
                "x": [1, 2, 5, 10, 20],
                "p10": [2, 3, 7, 18, 45],
                "p25": [3, 5, 11, 27, 68],
                "p50": [4, 7, 17, 42, 105],
                "p75": [6, 10, 25, 62, 150],
                "p90": [8, 14, 36, 90, 210],
                "hlines": [{"y": 30, "label": "30-day backlog threshold"}],
                "source_note": "Unit test fixture.",
            },
        ]
        for spec in specs:
            self.assertEqual(validate_chart_spec(spec), [], f"Unexpected error in {spec['type']}")
            for theme in ("print", "web"):
                svg_a = render_chart_svg(spec, theme=theme)
                svg_b = render_chart_svg(spec, theme=theme)
                self.assertEqual(svg_a, svg_b, f"Non-deterministic SVG for {spec['type']} ({theme})")
                root = ET.fromstring(svg_a)
                self.assertTrue(root.tag.endswith("svg"))

    def test_public_bundle_write_verify_and_tamper_detection(self) -> None:
        results, rt = run_model_sandboxed(SAMPLE_MODEL_PY, timeout_sec=15, verify_determinism=True)
        svg_p = render_chart_svg(results["chart_spec"], theme="print")
        svg_w = render_chart_svg(results["chart_spec"], theme="web")

        entries = sunday._load_recent_daily_entries("2026-12-25", lookback_days=7)
        self.assertGreaterEqual(len(entries), 1)
        target_entry = entries[-1]

        draft = {
            "title": "Why false-positive lockouts deter platforms from terminating urgent medical chats",
            "summary": "A threshold model tests why consumer AI labs resist hard session lockouts despite high sycophancy rates.",
            "method_summary": "We evaluate false-positive lockouts per true emergency across classifier specificity and prevalence.",
            "essay": "\n\n".join(
                [
                    f"Revisiting [the December 25th medical sycophancy dispatch](entry:{target_entry['date']}), "
                    + " ".join(["analytical"] * 125)
                    for _ in range(5)
                ]
            ),
            "figure_caption": "False-positive lockouts per true emergency caught across classifier specificity.",
            "results_table": {
                "caption": "False lockouts per true emergency by specificity",
                "columns": ["Specificity", "False lockouts / emergency"],
                "rows": [
                    ["94%", "7.8x"],
                    ["97% (baseline)", "4.0x"],
                    ["99.5%", "0.7x"],
                ],
            },
            "verdict": {
                "direction": "reinforces",
                "note": "The model reinforces the blind pricer's skepticism of hard session lockouts at realistic specificity.",
            },
            "model_caveats": "Assumes static classifier thresholds and omits multi-turn escalation banners.",
        }
        model_bundle = {
            "method_family": "decision_threshold",
            "method_summary": draft["method_summary"],
            "seed": results["seed"],
            "parameters": [
                {
                    "name": "Initial safety rate",
                    "symbol": "s0",
                    "kind": "empirical",
                    "value_or_dist": "95.6%",
                    "units": "",
                    "source_label": "Science (Dec 2026)",
                    "source_url": "https://pubmed.ncbi.nlm.nih.gov/43239884/",
                    "source_note": "Baseline safety rate across 360 graded chats.",
                },
                {
                    "name": "Emergency prevalence",
                    "symbol": "p",
                    "kind": "prior",
                    "value_or_dist": "0.8% (0.3%–2.0%)",
                    "units": "share of health chats",
                    "source_label": "Model prior",
                    "source_url": "",
                    "source_note": "Swept widely across plausible consumer query mixes.",
                },
                {
                    "name": "Classifier specificity",
                    "symbol": "sp",
                    "kind": "prior",
                    "value_or_dist": "90%–99.5%",
                    "units": "",
                    "source_label": "Model prior",
                    "source_url": "",
                    "source_note": "Sweep axis locating the 2:1 UX tolerance boundary.",
                },
            ],
            "supplemental_sources": [],
            "model_py": SAMPLE_MODEL_PY,
        }
        rounds = [
            {
                "round": 1,
                "elapsed_sec": 12.4,
                "url_statuses": [],
                "review": {
                    "verdict": "accept",
                    "requires_code_revision": False,
                    "method_and_code_review": {
                        "summary": "Equations and Monte Carlo loop match the stated specification.",
                        "code_correctness_ok": True,
                        "anti_mathiness_ok": True,
                        "issues": [],
                    },
                    "empirical_and_prose_review": {
                        "summary": "Empirical parameters match the Science citation and prose matches results.json.",
                        "prose_matches_results_ok": True,
                        "parameter_checks": [
                            {"parameter": "Initial safety rate", "status": "verified", "note": "Matches Science abstract."}
                        ],
                        "issues": [],
                    },
                    "public_review_note": "Accepted on Round 1 after verifying code, citations, and sensitivity sweep.",
                },
                "author_response": [],
            }
        ]
        models_meta = {
            "scout_model": "gemini-4-neon-high",
            "scout_label": "Gemini 4 Neon (high)",
            "editor_model": "claude-opus-5-6",
            "editor_label": "Claude Opus 5.6 (medium)",
            "author_model": "gemini-4-neon-high",
            "author_label": "Gemini 4 Neon (high)",
            "reviewer_model": "claude-opus-5-6",
            "reviewer_label": "Claude Opus 5.6 (medium)",
        }

        with tempfile.TemporaryDirectory(prefix="ai2027-test-study-") as tmp:
            tdir = Path(tmp)
            bundle_dir = tdir / "bundle"
            md_path = tdir / "2026-12-27.md"
            sunday._write_public_bundle(
                iso_date="2026-12-27",
                bundle_dir=bundle_dir,
                md_out_path=md_path,
                target_entry=target_entry,
                slate={"candidates": []},
                commission={"evaluations": []},
                brief={"entry_date": target_entry["date"], "method_family": "decision_threshold"},
                model_bundle=model_bundle,
                results=results,
                runtime_meta=rt,
                svg_print=svg_p,
                svg_web=svg_w,
                draft=draft,
                rounds=rounds,
                revision_snapshots=[],
                models_meta=models_meta,
                peer_review_status="pass",
                public_review_note=rounds[0]["review"]["public_review_note"],
                meta_rel_dir="meta/sunday-studies/2026-12-27",
            )
            ok, errs = verify_study_dir(bundle_dir)
            self.assertTrue(ok, f"Expected bundle verification to pass, got: {errs}")
            self.assertTrue((bundle_dir / "peer-review.md").exists())
            self.assertTrue((bundle_dir / "manifest.json").exists())

            # Tamper with results.json and confirm verifier fails
            rpath = bundle_dir / "results.json"
            rpath.write_text(rpath.read_text(encoding="utf-8").replace("20261227", "99999999"), encoding="utf-8")
            ok_tampered, errs_tampered = verify_study_dir(bundle_dir)
            self.assertFalse(ok_tampered)
            self.assertTrue(errs_tampered)

    def test_sanitize_public_text_strips_paths_and_emails(self) -> None:
        raw = "Error at /home/justing/Documents/secret/file.py sent to justin@example.com"
        cleaned = sanitize_public_text(raw)
        self.assertNotIn("/home/justing", cleaned)
        self.assertNotIn("justin@example.com", cleaned)

    def test_dry_run_cli_and_email_render(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "runner" / "sunday.py"), "--date", "2026-12-25", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("SUNDAY STUDY DRY-RUN (2026-12-25)", proc.stdout)
        self.assertIn("2026-12-25", proc.stdout)

        cfg = notify.load_config()
        study_payload = {
            "title": "Test Study",
            "target_entry": "2026-12-25",
            "target_title": "Medical AI sycophancy",
            "method_label": "Decision Threshold Analysis",
            "method_summary": "Threshold model over classifier specificity.",
            "essay": "Paragraph one revisiting [the study](entry:2026-12-25).\n\nParagraph two.",
            "verdict": {"direction": "reinforces", "note": "Reinforces pricer skepticism."},
            "model_caveats": "Stylized static threshold.",
            "peer_review_status": "pass",
            "peer_review_rounds": 1,
            "peer_review_note": "Verified on round 1.",
            "seed": 42,
        }
        html_out = notify.render_study_html("2026-12-27", study_payload, cfg, "Gemini / Opus")
        txt_out = notify.render_study_text("2026-12-27", study_payload, cfg, "Gemini / Opus")
        self.assertIn("Test Study", html_out)
        self.assertIn("STUDY VERDICT", txt_out)
        self.assertNotIn("entry:2026-12-25", txt_out)

    def test_agy_cmd_mode_auto_and_split_prompts(self) -> None:
        cmd = sunday._build_agy_cmd("agy", "gemini-4-neon-high", Path("/tmp/s.json"), "15m", "hello")
        self.assertIn("--sandbox", cmd)
        idx = cmd.index("--mode")
        self.assertEqual(cmd[idx + 1], "auto")
        t_idx = cmd.index("--print-timeout")
        self.assertEqual(cmd[t_idx + 1], "15m")

        entries = sunday._load_recent_daily_entries("2026-12-25", lookback_days=7)
        target = entries[-1]
        brief = {"entry_date": target["date"], "method_family": "decision_threshold", "refined_question": "Test?"}
        p_prompt = sunday.build_params_research_prompt("2026-12-27", brief, target)
        self.assertIn("at most 3-4 targeted web searches", p_prompt)
        c_prompt = sunday.build_code_authoring_prompt(
            "2026-12-27",
            brief,
            target,
            {"method_family": "decision_threshold", "method_summary": "Summary", "parameters": []},
        )
        self.assertIn("Do NOT run web searches", c_prompt)

    def test_inline_italic_rendering_preserves_math_stars(self) -> None:
        sys.path.insert(0, str(REPO_ROOT / "book"))
        import prepare as book_prepare  # noqa: E402

        sample = "Their study in *Science* found baseline gate R* drops to 17x while worst-case R* hits 738x."
        runs = book_prepare._parse_inline_runs(sample)
        italic_texts = [r["text"] for r in runs if r["type"] == "italic"]
        self.assertEqual(italic_texts, ["Science"])

        rendered = notify._render_inline_html(sample)
        self.assertIn("<em>Science</em>", rendered)
        self.assertIn("R* drops to 17x while worst-case R* hits 738x.", rendered)
        self.assertEqual(rendered.count("<em>"), 1)


if __name__ == "__main__":
    unittest.main()
