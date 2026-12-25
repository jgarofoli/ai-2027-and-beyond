#!/usr/bin/env python3
"""AST-guarded deterministic execution sandbox for Sunday Studies model.py scripts.

Zero third-party dependencies (stdlib only). Used by both `runner/sunday.py`
during generation and `runner/verify_study.py` for public reproducibility audits.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ALLOWED_TOP_IMPORTS = {
    "math",
    "statistics",
    "random",
    "json",
    "itertools",
    "collections",
    "dataclasses",
    "typing",
    "functools",
    "fractions",
    "decimal",
    "bisect",
    "heapq",
    "operator",
    "numpy",
    "scipy",
}

FORBIDDEN_NAMES = {
    "open",
    "exec",
    "eval",
    "compile",
    "__import__",
    "input",
    "breakpoint",
    "globals",
    "locals",
    "vars",
    "getattr",
    "setattr",
    "delattr",
    "memoryview",
    "help",
}

FORBIDDEN_ATTRS = {
    "__subclasses__",
    "__bases__",
    "__base__",
    "__mro__",
    "__globals__",
    "__builtins__",
    "__import__",
    "__code__",
    "__closure__",
    "__dict__",
    "__loader__",
    "__spec__",
    "system",
    "popen",
    "execv",
    "spawnv",
}

VALID_CHART_TYPES = {
    "threshold_curve",
    "density_comparison",
    "sensitivity_tornado",
    "survival_curve",
    "fan_chart",
}

HOME_PATH_RE = re.compile(r"/(?:home|Users)/[A-Za-z0-9._-]+(?:/[^\s\"'`<>)\]]*)?")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def sanitize_public_text(text: str) -> str:
    """Strip local home directory paths and private email addresses before archiving publicly."""
    if not text:
        return text
    cleaned = HOME_PATH_RE.sub("<local-path>", text)
    cleaned = EMAIL_RE.sub("<redacted-email>", cleaned)
    return cleaned


def sanitize_public_obj(obj: Any) -> Any:
    """Recursively sanitize strings inside JSON-serializable objects for public repo hygiene."""
    if isinstance(obj, str):
        return sanitize_public_text(obj)
    if isinstance(obj, list):
        return [sanitize_public_obj(v) for v in obj]
    if isinstance(obj, dict):
        return {k: sanitize_public_obj(v) for k, v in obj.items()}
    return obj


def validate_model_ast(code: str) -> List[str]:
    """Audit model.py AST against an explicit numerical-computing allowlist."""
    errors: List[str] = []
    if not code or not code.strip():
        return ["model.py is empty"]
    if len(code) > 60_000:
        return [f"model.py too large ({len(code)} chars; max 60,000)"]

    try:
        tree = ast.parse(code, filename="model.py")
    except SyntaxError as exc:
        return [f"SyntaxError in model.py at line {exc.lineno}: {exc.msg}"]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                if top not in ALLOWED_TOP_IMPORTS:
                    errors.append(
                        f"Line {node.lineno}: disallowed import '{alias.name}' "
                        f"(allowed: {', '.join(sorted(ALLOWED_TOP_IMPORTS))})"
                    )
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                errors.append(f"Line {node.lineno}: relative imports are disallowed")
                continue
            mod = node.module or ""
            top = mod.split(".", 1)[0]
            if top not in ALLOWED_TOP_IMPORTS:
                errors.append(
                    f"Line {node.lineno}: disallowed import from '{mod}' "
                    f"(allowed: {', '.join(sorted(ALLOWED_TOP_IMPORTS))})"
                )
        elif isinstance(node, ast.Name):
            if node.id in FORBIDDEN_NAMES:
                errors.append(f"Line {node.lineno}: disallowed builtin/name '{node.id}'")
        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_ATTRS:
                errors.append(f"Line {node.lineno}: disallowed attribute access '.{node.attr}'")

    return errors


def _check_finite(obj: Any, path: str = "results") -> List[str]:
    errors: List[str] = []
    if isinstance(obj, bool):
        return errors
    if isinstance(obj, float):
        if not math.isfinite(obj):
            errors.append(f"Non-finite float at {path}: {obj!r}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            errors.extend(_check_finite(item, f"{path}[{i}]"))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            errors.extend(_check_finite(v, f"{path}.{k}"))
    return errors


def validate_results_payload(results: Any) -> List[str]:
    """Validate structural and numerical sanity of results.json emitted by model.py."""
    errors: List[str] = []
    if not isinstance(results, dict):
        return ["model.py stdout must be a single JSON object"]

    errors.extend(_check_finite(results))

    seed = results.get("seed")
    if not isinstance(seed, int) or isinstance(seed, bool):
        errors.append("results.seed must be an integer")

    km = results.get("key_metrics")
    if not isinstance(km, dict) or not km:
        errors.append("results.key_metrics must be a non-empty object")

    sens = results.get("sensitivity")
    if not isinstance(sens, list) or len(sens) < 2:
        errors.append("results.sensitivity must be a list of at least 2 sensitivity rows")

    cs = results.get("chart_spec")
    if not isinstance(cs, dict):
        errors.append("results.chart_spec must be an object")
    else:
        ctype = str(cs.get("type", "")).strip()
        if ctype not in VALID_CHART_TYPES:
            errors.append(
                f"results.chart_spec.type={ctype!r} invalid; expected one of {sorted(VALID_CHART_TYPES)}"
            )

    # Optional quantile monotonicity check if quantiles dict is provided
    quantiles = results.get("quantiles")
    if isinstance(quantiles, dict):
        ordered_keys = [("p05", 5), ("p10", 10), ("p25", 25), ("p50", 50), ("p75", 75), ("p90", 90), ("p95", 95)]
        present = [(k, quantiles[k]) for k, _ in ordered_keys if isinstance(quantiles.get(k), (int, float))]
        for i in range(len(present) - 1):
            k1, v1 = present[i]
            k2, v2 = present[i + 1]
            if v1 > v2 + 1e-12:
                errors.append(f"Non-monotonic quantiles: {k1}={v1} > {k2}={v2}")

    return errors


def _make_preexec(timeout_sec: int, max_mem_mb: int = 1536):
    def _limits() -> None:
        try:
            import resource
            cpu_limit = max(5, int(timeout_sec) + 2)
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
            mem_bytes = int(max_mem_mb) * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
        except Exception:
            pass

    return _limits


def _sandbox_env() -> Dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONHASHSEED": "0",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
    }


def _imported_third_party(code: str) -> Dict[str, str]:
    """Detect whether model.py imports numpy/scipy and record their versions."""
    found: Dict[str, str] = {}
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return found
    tops: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                tops.add(a.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            tops.add(node.module.split(".", 1)[0])
    for pkg in ("numpy", "scipy"):
        if pkg in tops:
            try:
                mod = __import__(pkg)
                found[pkg] = str(getattr(mod, "__version__", "unknown"))
            except Exception:
                found[pkg] = "not-installed"
    return found


def _execute_once(code: str, timeout_sec: int) -> Tuple[Dict[str, Any], float]:
    with tempfile.TemporaryDirectory(prefix="ai2027-study-sandbox-") as tmpdir:
        script_path = Path(tmpdir) / "model.py"
        script_path.write_text(code, encoding="utf-8")

        t0 = time.monotonic()
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(script_path)],
                cwd=tmpdir,
                env=_sandbox_env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                preexec_fn=_make_preexec(timeout_sec) if os.name == "posix" else None,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"model.py exceeded {timeout_sec}s execution timeout") from exc
        elapsed = round(time.monotonic() - t0, 3)

        if proc.returncode != 0:
            err_tail = sanitize_public_text((proc.stderr or proc.stdout).strip()[-1000:])
            raise RuntimeError(f"model.py exited {proc.returncode}: {err_tail}")

        raw_out = proc.stdout.strip()
        if not raw_out:
            raise RuntimeError("model.py produced empty stdout; expected JSON results object")
        try:
            parsed = json.loads(raw_out)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"model.py stdout is not valid JSON: {exc}") from exc
        return parsed, elapsed


def approx_equal(a: Any, b: Any, rel_tol: float = 1e-9, abs_tol: float = 1e-12) -> Tuple[bool, str]:
    """Compare two JSON structures recursively with tight floating-point tolerance."""
    if type(a) is bool or type(b) is bool:
        if a is b:
            return True, ""
        return False, f"bool mismatch: {a!r} != {b!r}"
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if math.isclose(float(a), float(b), rel_tol=rel_tol, abs_tol=abs_tol):
            return True, ""
        return False, f"numeric mismatch: {a!r} != {b!r}"
    if type(a) is not type(b):
        return False, f"type mismatch: {type(a).__name__} != {type(b).__name__}"
    if isinstance(a, list):
        if len(a) != len(b):
            return False, f"list length mismatch: {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            ok, msg = approx_equal(x, y, rel_tol=rel_tol, abs_tol=abs_tol)
            if not ok:
                return False, f"[{i}]: {msg}"
        return True, ""
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            missing = sorted(set(b.keys()) - set(a.keys()))
            extra = sorted(set(a.keys()) - set(b.keys()))
            return False, f"dict keys mismatch (missing={missing}, extra={extra})"
        for k in sorted(a.keys()):
            ok, msg = approx_equal(a[k], b[k], rel_tol=rel_tol, abs_tol=abs_tol)
            if not ok:
                return False, f".{k}: {msg}"
        return True, ""
    if a == b:
        return True, ""
    return False, f"value mismatch: {a!r} != {b!r}"


def run_model_sandboxed(
    code: str,
    timeout_sec: int = 30,
    verify_determinism: bool = True,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """AST-validate, execute in an isolated sandbox, and verify determinism of model.py.

    Returns (results_dict, runtime_meta_dict). Raises ValueError/RuntimeError on failure.
    """
    ast_errors = validate_model_ast(code)
    if ast_errors:
        raise ValueError("AST safety check failed:\n- " + "\n- ".join(ast_errors))

    results_1, elapsed_1 = _execute_once(code, timeout_sec=timeout_sec)
    val_errors = validate_results_payload(results_1)
    if val_errors:
        raise ValueError("results.json validation failed:\n- " + "\n- ".join(val_errors))

    deterministic = False
    if verify_determinism:
        results_2, _ = _execute_once(code, timeout_sec=timeout_sec)
        ok, diff_msg = approx_equal(results_1, results_2, rel_tol=0.0, abs_tol=0.0)
        if not ok:
            raise ValueError(
                f"model.py is non-deterministic across repeated runs with same seed ({diff_msg})"
            )
        deterministic = True

    canonical_json = json.dumps(results_1, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    meta = {
        "python_version": platform.python_version(),
        "packages": _imported_third_party(code),
        "seed": results_1["seed"],
        "elapsed_sec": elapsed_1,
        "deterministic": deterministic,
        "model_sha256": sha256_text(code),
        "results_sha256": sha256_text(canonical_json),
    }
    return results_1, meta
