"""Small, reproducible synthetic uncertainty experiment; no foundation-model claim."""

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy

from robust_joint import anytime_tv_radius, entropic_value, tv_entropic_bounds


def adaptive_coverage(seed, trials, steps, alpha):
    rng = np.random.default_rng(seed)
    kernels = np.array([[.015, .985, 0, 0, 0], [.10, .35, .55, 0, 0],
                        [.01, .20, .39, .40, 0], [.02, .13, .25, .30, .30]])
    sizes, rows = [2, 3, 4, 5], len(kernels)
    rewards = np.array([[-2, 1, 0, 0, 0], [-1, 0, 1, 0, 0],
                        [-2, -.5, .3, 1, 0], [-2, -.8, 0, .4, 1]])
    radii = np.ones((rows, steps + 1))
    for row, size in enumerate(sizes):
        radii[row, 1:] = [anytime_tv_radius(n, size, rows, alpha)
                          for n in range(1, steps + 1)]
    counts = np.zeros((trials, rows, 5), dtype=np.int64)
    totals = np.zeros((trials, rows), dtype=np.int64)
    observed_reward = np.zeros((trials, rows))
    violations = np.zeros(trials, dtype=bool)
    margin = float("inf")
    trial_indices = np.arange(trials)
    for step in range(steps):
        if step < rows:
            selected = np.full(trials, step, dtype=int)
        else:
            scores = observed_reward / np.maximum(totals, 1)
            scores += np.sqrt(2 * np.log(step + 1) / np.maximum(totals, 1))
            selected = scores.argmax(axis=1)
            explore = rng.random(trials) < .15
            selected[explore] = rng.integers(rows, size=int(explore.sum()))
        # The selection above uses past observations only; true kernels are simulator-only.
        draws = rng.random(trials)
        cumulative = np.cumsum(kernels[selected], axis=1)
        cumulative[:, -1] = 1.0
        atoms = (draws[:, None] > cumulative).sum(axis=1)
        counts[trial_indices, selected, atoms] += 1
        totals[trial_indices, selected] += 1
        observed_reward[trial_indices, selected] += rewards[selected, atoms]
        n = totals[trial_indices, selected]
        empirical = counts[trial_indices, selected] / n[:, None]
        tv = np.abs(empirical - kernels[selected]).sum(axis=1) / 2
        current_margin = radii[selected, n] - tv
        margin = min(margin, float(current_margin.min()))
        violations |= current_margin < -1e-12
    return {"trials": trials, "visits_per_trial": steps, "declared_rows": rows,
            "support_sizes": sizes, "alpha_per_whole_trial": alpha,
            "anytime_family_failures": int(violations.sum()),
            "failure_fraction": float(violations.mean()),
            "minimum_radius_minus_true_tv": margin,
            "final_min_row_visits": int(totals.min()),
            "final_max_row_visits": int(totals.max()),
            "interpretation": "diagnostic simulation, not a proof of nominal coverage"}


def rare_failure_comparison(seed, repeats, alpha):
    rng = np.random.default_rng(seed)
    payoffs, eta, safe = [-8.0, 1.5], 1.0, .4
    output = []
    for n in (256, 2048, 16384):
        radius = anytime_tv_radius(n, 2, 1, alpha)
        for failure_probability in (0.0, .0001, .0005, .002, .01):
            true_ce = entropic_value([failure_probability, 1-failure_probability],
                                     payoffs, eta)
            bad_counts = rng.binomial(n, failure_probability, size=repeats)
            nominal_actions, robust_actions, missed = [], [], 0
            for bad in bad_counts:
                interval = tv_entropic_bounds([bad/n, 1-bad/n], payoffs, eta, radius)
                nominal_actions.append(interval.nominal > safe)
                robust_actions.append(interval.lower > safe)
                missed += not (interval.lower - 1e-12 <= true_ce <= interval.upper + 1e-12)
            nominal_values = np.where(nominal_actions, true_ce, safe)
            robust_values = np.where(robust_actions, true_ce, safe)
            optimal = max(safe, true_ce)
            nominal_rate, robust_rate = float(np.mean(nominal_actions)), float(np.mean(robust_actions))
            # Root CE aggregates actual payoff law over training randomness, not mean conditional CE.
            nominal_root = entropic_value([1-nominal_rate, nominal_rate*failure_probability,
                                            nominal_rate*(1-failure_probability)],
                                           [safe]+payoffs, eta)
            robust_root = entropic_value([1-robust_rate, robust_rate*failure_probability,
                                           robust_rate*(1-failure_probability)],
                                          [safe]+payoffs, eta)
            output.append({"n": n, "failure_probability": failure_probability,
                           "true_continue_ce": true_ce, "safe_ce": safe,
                           "radius": radius, "repeats": repeats,
                           "zero_failure_samples": int((bad_counts == 0).sum()),
                           "nominal_continue_rate": nominal_rate,
                           "robust_continue_rate": robust_rate,
                           "nominal_mean_conditional_regret": float(np.mean(optimal-nominal_values)),
                           "robust_mean_conditional_regret": float(np.mean(optimal-robust_values)),
                           "nominal_empirical_training_mixture_root_ce": nominal_root,
                           "robust_empirical_training_mixture_root_ce": robust_root,
                           "interval_misses": missed})
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results.json")
    parser.add_argument("--trials", type=int, default=256)
    parser.add_argument("--steps", type=int, default=2048)
    parser.add_argument("--repeats", type=int, default=512)
    args = parser.parse_args()
    if args.trials < 1 or args.steps < 4 or args.repeats < 1:
        raise ValueError("positive sample counts and at least four adaptive visits required")
    started = time.perf_counter()
    folder = Path(__file__).resolve().parent
    source_hashes = {name: hashlib.sha256((folder/name).read_bytes()).hexdigest()
                     for name in ("robust_joint.py", "experiment.py", "test_robust_joint.py")}
    unseen = tv_entropic_bounds([0, 1], [-8, 1.5], 1,
                                anytime_tv_radius(1000, 2, 1, .05))
    n_drift = 8192
    drift_empirical, current_kernel = [.5, .5], [.01, .99]
    result = {
        "scope": "finite declared-support joint-law research, synthetic data only",
        "base_commit": "dcf21de7635ae7f295f87748bee040bc49f62bd5",
        "revision": "remote-v2-root-ce",
        "seeds": {"adaptive": 721004, "rare_failure": 721005},
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "scipy": scipy.__version__, "system": platform.system()},
        "source_sha256": source_hashes,
        "adaptive_coverage": adaptive_coverage(721004, args.trials, args.steps, .05),
        "rare_failure_comparison": rare_failure_comparison(721005, args.repeats, .05),
        "unseen_bad_atom_example": asdict(unseen),
        "invalid_drift_counterexample": {
            "n": n_drift, "empirical": drift_empirical, "current_kernel": current_kernel,
            "tv": sum(abs(a-b) for a, b in zip(drift_empirical, current_kernel))/2,
            "radius_if_falsely_pooled": anytime_tv_radius(n_drift, 2, 1, .05),
            "status": "stationarity violated; pooled interval must not be used"},
        "limitations": ["complete finite support is externally assumed, not inferred",
                        "silent kernel drift cannot be ruled out by an identity string",
                        "floating-point calculations have no directed rounding bound",
                        "conservative robust selection can have higher true regret",
                        "root CE uses the empirical mixture over training repetitions",
                        "no natural multimodal generation or general NDU efficacy measured"]}
    result["elapsed_seconds"] = time.perf_counter() - started
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": args.output, "elapsed_seconds": result["elapsed_seconds"],
                      "coverage": result["adaptive_coverage"]}, indent=2))


if __name__ == "__main__":
    main()
