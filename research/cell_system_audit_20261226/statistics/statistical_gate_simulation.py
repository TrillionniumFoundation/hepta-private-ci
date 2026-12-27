"""Null-only demonstrations of selection and repeated-look error.

This script is a statistical-method sanity check. It does not benchmark Hepta,
establish RSI, or substitute for a theorem's assumptions.
"""
from pathlib import Path
import json
import numpy as np
from scipy.stats import beta, binom, norm


def rate(count, total):
    return {
        "false_acceptances": int(count),
        "replications": int(total),
        "rate": float(count / total),
        "binomial_95_interval": [
            float(beta.ppf(0.025, count, total - count + 1)) if count else 0.0,
            float(beta.ppf(0.975, count + 1, total - count)) if count < total else 1.0,
        ],
    }


def main():
    rng = np.random.default_rng(20261226)
    alpha = 0.05
    replications = 20000
    candidates = 100
    z = rng.standard_normal((replications, candidates))
    maxima = z.max(axis=1)
    selection = {
        "model": "independent N(0,1) candidate score errors; all true gains zero",
        "candidates": candidates,
        "naive_per_candidate_5pct": rate((maxima >= norm.isf(alpha)).sum(), replications),
        "bonferroni_5pct_family": rate((maxima >= norm.isf(alpha / candidates)).sum(), replications),
        "theoretical_naive_family_error": float(1 - (1 - alpha) ** candidates),
        "theoretical_bonferroni_family_error": float(1 - (1 - alpha / candidates) ** candidates),
        "mean_selected_score_error_in_standard_errors": float(maxima.mean()),
    }
    del z, maxima

    sequential_reps = 10000
    max_n = 2048
    min_n = 32
    n = np.arange(1, max_n + 1)
    check = n >= min_n
    exact_reject_successes = binom.isf(alpha, n, 0.5) + 1
    alpha_n = alpha / (n * (n + 1))
    lower_boundary_sum = np.sqrt(2 * n * np.log(1 / alpha_n))
    betting_fraction = 0.1
    counts = {"naive_exact_fixed_n_test_repeated": 0, "e_process": 0,
              "telescoping_hoeffding": 0}
    for start in range(0, sequential_reps, 500):
        batch = min(500, sequential_reps - start)
        outcomes = rng.integers(0, 2, size=(batch, max_n), dtype=np.int8)
        successes = outcomes.cumsum(axis=1)
        signs = 2 * outcomes - 1
        sums = 2 * successes - n
        log_e = np.log1p(betting_fraction * signs).cumsum(axis=1)
        counts["naive_exact_fixed_n_test_repeated"] += np.any(
            (successes >= exact_reject_successes) & check, axis=1).sum()
        counts["e_process"] += np.any(
            (log_e >= np.log(1 / alpha)) & check, axis=1).sum()
        counts["telescoping_hoeffding"] += np.any(
            (sums > lower_boundary_sum) & check, axis=1).sum()

    sequential = {
        "model": "one frozen candidate; iid fair paired differences D in {-1,+1}",
        "first_look": min_n,
        "last_look": max_n,
        "alpha": alpha,
        "betting_fraction_fixed_before_data": betting_fraction,
        "results": {key: rate(value, sequential_reps) for key, value in counts.items()},
        "interpretation": "Null simulation only; error validity comes from stated independence/boundedness and martingale/union-bound arguments.",
    }
    result = {"seed": 20261226, "selection": selection, "sequential": sequential}
    target = Path(__file__).with_suffix(".json")
    target.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
