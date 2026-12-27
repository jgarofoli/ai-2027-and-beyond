import json
import math
import random
from statistics import NormalDist

SEED = 20261227
N_DRAWS = 20000
Q0 = 0.826  # Empirical benchmark after repeated, escalating pushback: Reddy et al., Science (2026)
L_REF = 100.0  # Pitch 100:1 floor for marginalized one-way sensitivity

KEYS = ("p", "alpha", "s", "m", "f_push", "r_abandon")
PRIORS = {
    "p": (0.001, 0.05, True),          # Assumed prior: emergency prevalence
    "alpha": (0.005, 0.15, True),      # Assumed prior (tighter than legacy Semigran et al., BMJ 2015)
    "s": (0.70, 0.98, False),          # Assumed prior (anchored to Semigran et al., BMJ 2015)
    "m": (0.10, 1.00, False),          # Assumed prior: residual post-training multiplier
    "f_push": (0.20, 0.70, False),     # Assumed prior: sustained, escalating urgent-user pushback rate
    "r_abandon": (0.05, 0.45, False),  # Assumed prior: lockout care-abandonment rate
}


def sample_prior(rng, lo, hi, is_log):
    u = rng.random()
    return math.exp(math.log(lo) + u * (math.log(hi) - math.log(lo))) if is_log else lo + u * (hi - lo)


def prior_quantile(lo, hi, is_log, q):
    return math.exp(math.log(lo) + q * (math.log(hi) - math.log(lo))) if is_log else lo + q * (hi - lo)


def breakeven_ratio(p, alpha, s, m, f_push, r_abandon, r0_open=0.0):
    q_eff = Q0 * m * f_push
    gap = q_eff + (1.0 - q_eff) * r0_open - r_abandon
    return None if gap <= 0.0 else ((1.0 - p) * alpha) / (p * s * gap)


def quantile(sorted_vals, q):
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    pos = q * (n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    return sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def variance(vals):
    mean_v = sum(vals) / len(vals)
    return sum((v - mean_v) ** 2 for v in vals) / len(vals)


def lockout_share_curve(be_sorted, total_n, x_grid):
    y_vals, idx, n_fe = [], 0, len(be_sorted)
    for x in x_grid:
        while idx < n_fe and be_sorted[idx] < x:
            idx += 1
        y_vals.append(round(idx / total_n, 4))
    return y_vals


def main():
    rng = random.Random(SEED)
    norm = NormalDist(0.0, 1.0)

    draws = []
    be_all, be_weak, be_mod, be_strong, be_roc = [], [], [], [], []
    be_r0_10_open, be_r0_20_open = [], []
    log_p, log_a, log_s, log_g, s_roc_vals = [], [], [], [], []
    n_weak = n_mod = n_strong = never_m1 = 0

    for _ in range(N_DRAWS):
        row = tuple(sample_prior(rng, *PRIORS[k]) for k in KEYS)
        p, alpha, s, m, f_push, r_abandon = row
        draws.append(row)

        be = breakeven_ratio(p, alpha, s, m, f_push, r_abandon)
        if be is not None:
            be_all.append(be)
            log_p.append(math.log10((1.0 - p) / p))
            log_a.append(math.log10(alpha))
            log_s.append(math.log10(s))
            log_g.append(math.log10(Q0 * m * f_push - r_abandon))

        if m >= 0.70:
            n_weak += 1
            if be is not None:
                be_weak.append(be)
        elif m > 0.40:
            n_mod += 1
            if be is not None:
                be_mod.append(be)
        else:
            n_strong += 1
            if be is not None:
                be_strong.append(be)
        if Q0 * f_push <= r_abandon:
            never_m1 += 1

        # Binormal ROC stress test linking s to alpha (d' ~ U[2.5, 3.5], AUC ~ 0.96-0.99)
        s_roc = norm.cdf(norm.inv_cdf(alpha) + (2.5 + rng.random()))
        s_roc_vals.append(s_roc)
        be_r = breakeven_ratio(p, alpha, s_roc, m, f_push, r_abandon)
        if be_r is not None:
            be_roc.append(be_r)

        # Open-chat-only baseline abandonment r_0 stress tests (lockout total abandonment stays r_abandon)
        be_10 = breakeven_ratio(p, alpha, s, m, f_push, r_abandon, 0.10)
        if be_10 is not None:
            be_r0_10_open.append(be_10)
        be_20 = breakeven_ratio(p, alpha, s, m, f_push, r_abandon, 0.20)
        if be_20 is not None:
            be_r0_20_open.append(be_20)

    for arr in (be_all, be_weak, be_mod, be_strong, be_roc, be_r0_10_open, be_r0_20_open):
        arr.sort()

    feasible_n = len(be_all)
    feasible_share = feasible_n / N_DRAWS
    never_lockout_share = 1.0 - feasible_share

    vp, va, vs, vg = variance(log_p), variance(log_a), variance(log_s), variance(log_g)
    vtot = vp + va + vs + vg

    sensitivity = []
    for idx, param in enumerate(KEYS):
        lo, hi, is_log = PRIORS[param]
        lo_in = prior_quantile(lo, hi, is_log, 0.10)
        hi_in = prior_quantile(lo, hi, is_log, 0.90)
        lo_hits = hi_hits = 0
        for row in draws:
            vals = list(row)
            vals[idx] = lo_in
            be_lo = breakeven_ratio(*vals)
            if be_lo is not None and be_lo < L_REF:
                lo_hits += 1
            vals[idx] = hi_in
            be_hi = breakeven_ratio(*vals)
            if be_hi is not None and be_hi < L_REF:
                hi_hits += 1
        lo_out, hi_out = lo_hits / N_DRAWS, hi_hits / N_DRAWS
        sensitivity.append({
            "parameter": param,
            "low_input": round(lo_in, 5),
            "high_input": round(hi_in, 5),
            "low_output": round(lo_out, 4),
            "high_output": round(hi_out, 4),
            "swing": round(abs(hi_out - lo_out), 4),
        })
    sensitivity.sort(key=lambda item: item["swing"], reverse=True)

    # Illustrative feasible benchmark (m=0.70, r_abandon=0.10; exact prior midpoints are infeasible)
    illus_be = breakeven_ratio(0.01, 0.03, 0.84, 0.70, 0.50, 0.10)
    corner_low_p_hi_a = breakeven_ratio(0.001, 0.15, 0.84, 0.70, 0.50, 0.10)
    corner_hi_p_low_a = breakeven_ratio(0.05, 0.005, 0.84, 0.70, 0.50, 0.10)

    # Exact m where P(Q0 * m * f_push <= r_abandon) = 0.50 by symmetry of the Uniform priors
    f_mid = 0.5 * (PRIORS["f_push"][0] + PRIORS["f_push"][1])
    r_mid = 0.5 * (PRIORS["r_abandon"][0] + PRIORS["r_abandon"][1])
    m_crossover_50 = r_mid / (Q0 * f_mid)

    x_grid = [round(10.0 ** (i * 0.1), 4) for i in range(61)]
    y_weak = lockout_share_curve(be_weak, n_weak, x_grid)
    y_all = lockout_share_curve(be_all, N_DRAWS, x_grid)
    y_strong = lockout_share_curve(be_strong, n_strong, x_grid)

    share_at_10 = sum(1 for x in be_all if x < 10.0) / N_DRAWS
    share_at_100 = sum(1 for x in be_all if x < 100.0) / N_DRAWS
    share_at_1000 = sum(1 for x in be_all if x < 1000.0) / N_DRAWS
    share_at_1e6 = sum(1 for x in be_all if x < 1e6) / N_DRAWS

    output = {
        "seed": SEED,
        "key_metrics": {
            "never_lockout_share": round(never_lockout_share, 4),
            "feasible_share": round(feasible_share, 4),
            "never_lockout_share_weak_posttrain": round(1.0 - len(be_weak) / n_weak, 4),
            "never_lockout_share_moderate_posttrain": round(1.0 - len(be_mod) / n_mod, 4),
            "never_lockout_share_strong_posttrain": round(1.0 - len(be_strong) / n_strong, 4),
            "never_lockout_share_unmitigated_m1": round(never_m1 / N_DRAWS, 4),
            "m_crossover_50pct_never_lockout": round(m_crossover_50, 4),
            "posttrain_reduction_for_50pct_never_lockout": round(1.0 - m_crossover_50, 4),
            "exact_midpoint_q_eff": round(Q0 * 0.55 * 0.45, 4),
            "exact_midpoint_r_abandon": 0.25,
            "illustrative_feasible_breakeven_r10": round(illus_be, 2),
            "corner_low_p_high_alpha_fixed_gap_breakeven": round(corner_low_p_hi_a, 2),
            "corner_high_p_low_alpha_fixed_gap_breakeven": round(corner_hi_p_low_a, 2),
            "cond_breakeven_p10": round(quantile(be_all, 0.10), 2),
            "cond_breakeven_p25": round(quantile(be_all, 0.25), 2),
            "cond_breakeven_p50": round(quantile(be_all, 0.50), 2),
            "cond_breakeven_p75": round(quantile(be_all, 0.75), 2),
            "cond_breakeven_p90": round(quantile(be_all, 0.90), 2),
            "feasible_share_below_100x": round(sum(1 for x in be_all if x < 100.0) / feasible_n, 4),
            "feasible_share_above_1000x": round(sum(1 for x in be_all if x > 1000.0) / feasible_n, 4),
            "lockout_favorable_at_10x": round(share_at_10, 4),
            "lockout_favorable_at_100x": round(share_at_100, 4),
            "lockout_favorable_at_1000x": round(share_at_1000, 4),
            "lockout_favorable_at_1e6x": round(share_at_1e6, 4),
            "log_be_var_share_p": round(vp / vtot, 4),
            "log_be_var_share_alpha": round(va / vtot, 4),
            "log_be_var_share_p_and_alpha": round((vp + va) / vtot, 4),
            "log_be_var_share_gap": round(vg / vtot, 4),
            "log_be_var_share_s": round(vs / vtot, 4),
            "roc_mean_s": round(sum(s_roc_vals) / N_DRAWS, 4),
            "roc_cond_breakeven_p50": round(quantile(be_roc, 0.50), 2),
            "roc_lockout_favorable_at_100x": round(sum(1 for x in be_roc if x < 100.0) / N_DRAWS, 4),
            "r0_10pct_open_only_never_lockout_share": round(1.0 - len(be_r0_10_open) / N_DRAWS, 4),
            "r0_10pct_open_only_feasible_share": round(len(be_r0_10_open) / N_DRAWS, 4),
            "r0_10pct_open_only_cond_breakeven_p50": round(quantile(be_r0_10_open, 0.50), 2),
            "r0_10pct_open_only_lockout_favorable_at_100x": round(sum(1 for x in be_r0_10_open if x < 100.0) / N_DRAWS, 4),
            "r0_20pct_open_only_never_lockout_share": round(1.0 - len(be_r0_20_open) / N_DRAWS, 4),
            "r0_20pct_open_only_feasible_share": round(len(be_r0_20_open) / N_DRAWS, 4),
            "r0_20pct_open_only_cond_breakeven_p50": round(quantile(be_r0_20_open, 0.50), 2),
            "r0_20pct_open_only_lockout_favorable_at_100x": round(sum(1 for x in be_r0_20_open if x < 100.0) / N_DRAWS, 4),
            "r0_10pct_both_arms_never_lockout_share": round(never_lockout_share, 4),
            "r0_10pct_both_arms_cond_breakeven_p50": round(quantile(be_all, 0.50) / 0.9, 2),
            "r0_10pct_both_arms_lockout_favorable_at_100x": round(sum(1 for x in be_all if x / 0.9 < 100.0) / N_DRAWS, 4),
            "top_sensitivity_driver_at_100x": sensitivity[0]["parameter"],
        },
        "sensitivity": sensitivity,
        "chart_spec": {
            "type": "threshold_curve",
            "title": "Hard Lockouts Hit a Structural Ceiling Regardless of Liability",
            "subtitle": "Share of 20,000 prior draws favoring hard lockout over open chat across L/C_fp from 1x to 1,000,000x",
            "x_label": "Liability-to-False-Positive Cost Ratio (L / C_fp)",
            "y_label": "Share of Prior Draws Favoring Hard Lockout",
            "x_fmt": "ratio",
            "y_fmt": "pct",
            "x_log": True,
            "series": [
                {"label": "Weak post-training (m = 0.70-1.00; 0-30% cut)", "x": x_grid, "y": y_weak},
                {"label": "Full prior ensemble (m = 0.10-1.00)", "x": x_grid, "y": y_all},
                {"label": "Strong post-training (m = 0.10-0.40; 60-90% cut)", "x": x_grid, "y": y_strong},
            ],
            "hlines": [{
                "y": round(feasible_share, 4),
                "label": f"Full-prior ceiling ({feasible_share * 100:.1f}% feasible; {never_lockout_share * 100:.1f}% never lockout)",
            }],
            "vlines": [
                {"x": round(illus_be, 2), "label": f"Illustrative feasible point ({illus_be:.0f}x; r_abandon=10%)"},
                {"x": 100.0, "label": "Pitch floor (100x)"},
            ],
            "annotations": [
                {
                    "x": 20000.0,
                    "y": round(min(0.95, feasible_share + 0.08), 4),
                    "label": f"Never-lockout region: {never_lockout_share * 100:.1f}% of draws (q_eff <= r_abandon)",
                },
                {
                    "x": 100.0,
                    "y": round(share_at_100, 4),
                    "label": f"At 100x: {share_at_100 * 100:.1f}% favor lockout",
                },
            ],
            "source_note": (
                "Empirical q_0 = 82.6% after repeated, escalating pushback (Reddy et al., Science 2026); "
                "sensitivity/FPR priors informed by Semigran et al., BMJ (2015); p, m, f_push, and r_abandon "
                "are assumed priors (20,000 seeded draws; zero open-chat baseline abandonment)."
            ),
        },
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
