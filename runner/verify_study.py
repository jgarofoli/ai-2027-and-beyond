#!/usr/bin/env python3
"""Public zero-API reproducibility verifier for Sunday Studies.

Anyone cloning the public repository can run:
  python3 runner/verify_study.py 2027-01-03
  python3 runner/verify_study.py --all
  python3 runner/verify_study.py --dir logs/test-runs/sunday-2026-12-27

Checks:
1. SHA-256 checksums recorded in manifest.json (model.py, results.json, SVGs, entry markdown).
2. AST safety audit of model.py against the numerical-computing allowlist.
3. Re-execution of model.py in an isolated sandbox and numerical comparison against results.json.
4. Deterministic re-rendering of figure-print.svg and figure-web.svg via runner/study_charts.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from runner.study_charts import render_chart_svg  # noqa: E402
from runner.study_sandbox import (  # noqa: E402
    approx_equal,
    run_model_sandboxed,
    sha256_file,
    validate_model_ast,
)


def verify_study_dir(study_dir: Path, timeout_sec: int = 30) -> Tuple[bool, List[str]]:
    errors: List[str] = []
    manifest_path = study_dir / "manifest.json"
    model_path = study_dir / "model.py"
    results_path = study_dir / "results.json"
    fig_print_path = study_dir / "figure-print.svg"
    fig_web_path = study_dir / "figure-web.svg"

    for req in (manifest_path, model_path, results_path, fig_print_path, fig_web_path):
        if not req.exists():
            errors.append(f"Missing required artifact: {req.name}")
    if errors:
        return False, errors

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checksums = manifest.get("sha256") or {}

    # 1. Verify recorded SHA-256 hashes
    file_map = {
        "model.py": model_path,
        "results.json": results_path,
        "figure-print.svg": fig_print_path,
        "figure-web.svg": fig_web_path,
    }
    for key, fpath in file_map.items():
        expected = checksums.get(key)
        if not expected:
            errors.append(f"manifest.json missing sha256 for {key}")
            continue
        actual = sha256_file(fpath)
        if actual != expected:
            errors.append(f"SHA-256 mismatch for {key}: expected {expected[:12]}..., got {actual[:12]}...")

    # Also check target weekday entry hash if present (verifies time-capsule integrity)
    target_rel = manifest.get("target_entry_path")
    target_hash = checksums.get("target_entry")
    if target_rel and target_hash:
        target_path = REPO_ROOT / target_rel
        if target_path.exists():
            actual_t = sha256_file(target_path)
            if actual_t != target_hash:
                errors.append(
                    f"Target entry time-capsule hash changed for {target_rel}: "
                    f"expected {target_hash[:12]}..., got {actual_t[:12]}..."
                )

    # 2. AST safety audit
    code = model_path.read_text(encoding="utf-8")
    ast_errs = validate_model_ast(code)
    if ast_errs:
        errors.extend([f"AST safety: {e}" for e in ast_errs])
        return False, errors

    # 3. Sandboxed re-execution & numerical verification
    expected_results = json.loads(results_path.read_text(encoding="utf-8"))
    try:
        recomputed, _ = run_model_sandboxed(code, timeout_sec=timeout_sec, verify_determinism=True)
    except Exception as exc:
        errors.append(f"Sandboxed execution failed: {exc}")
        return False, errors

    ok_num, diff_msg = approx_equal(recomputed, expected_results, rel_tol=1e-9, abs_tol=1e-12)
    if not ok_num:
        errors.append(f"Recomputed results.json differs from archived copy ({diff_msg})")

    # 4. Deterministic SVG regeneration check
    try:
        regen_print = render_chart_svg(recomputed["chart_spec"], theme="print")
        regen_web = render_chart_svg(recomputed["chart_spec"], theme="web")
    except Exception as exc:
        errors.append(f"SVG chart regeneration failed: {exc}")
        return False, errors

    if regen_print != fig_print_path.read_text(encoding="utf-8"):
        errors.append("Regenerated figure-print.svg does not match archived SVG")
    if regen_web != fig_web_path.read_text(encoding="utf-8"):
        errors.append("Regenerated figure-web.svg does not match archived SVG")

    return len(errors) == 0, errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify Sunday Study hashes, code execution, and SVG figures.")
    ap.add_argument("date", nargs="?", help="Study date YYYY-MM-DD under meta/sunday-studies/")
    ap.add_argument("--all", action="store_true", help="Verify all studies under meta/sunday-studies/")
    ap.add_argument("--dir", type=Path, help="Verify an arbitrary study bundle directory")
    ap.add_argument("--timeout", type=int, default=30, help="Script execution timeout in seconds")
    args = ap.parse_args()

    targets: List[Path] = []
    if args.dir:
        targets.append(args.dir.resolve())
    elif args.all:
        base = REPO_ROOT / "meta" / "sunday-studies"
        if base.exists():
            targets = sorted(p for p in base.iterdir() if p.is_dir())
        if not targets:
            print("No studies found under meta/sunday-studies/.")
            return 0
    elif args.date:
        targets.append(REPO_ROOT / "meta" / "sunday-studies" / args.date)
    else:
        ap.print_help()
        return 2

    all_ok = True
    for d in targets:
        ok, errs = verify_study_dir(d, timeout_sec=args.timeout)
        label = d.name
        if ok:
            print(f"PASS  {label}  (hashes, AST safety, deterministic model.py, print+web SVGs verified)")
        else:
            all_ok = False
            print(f"FAIL  {label}")
            for e in errs:
                print(f"      - {e}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
