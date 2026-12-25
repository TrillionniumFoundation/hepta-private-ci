"""Summarize every registered run without dropping failures or changing selection."""

import json
from pathlib import Path
import statistics as st
import sys


def summarize(directory):
    directory = Path(directory)
    plan = json.loads((directory / "plan.json").read_text())
    runs = [json.loads(path.read_text()) for path in sorted(directory.glob("seed_*.json"))]
    expected = len(plan["seeds"]) * len(plan["rho"]) * len(plan["training_samples"])
    keys = {(r["seed"], r["rho"], r["n"]) for r in runs}
    required = {(s, rho, n) for s in plan["seeds"] for rho in plan["rho"] for n in plan["training_samples"]}
    if keys != required or len(runs) != expected:
        raise ValueError("registered panel is incomplete or contains duplicates")
    rows = []
    for rho in plan["rho"]:
        for n in plan["training_samples"]:
            subset = [r for r in runs if r["rho"] == rho and r["n"] == n]
            for method in plan["methods"]:
                values = []
                for record in subset:
                    matches = [m for m in record["results"] if m["method"] == method]
                    if len(matches) != 1:
                        raise ValueError("missing or repeated method")
                    values.append(matches[0])
                first = [m["first_threshold_seconds"] for m in values if m["first_threshold_seconds"] is not None]
                rows.append({
                    "rho_noise": rho, "training_samples": n, "method": method,
                    "seeds": len(values),
                    "test_nll_mean": st.mean(v["test"]["nll"] for v in values),
                    "test_nll_std": st.stdev(v["test"]["nll"] for v in values),
                    "accuracy_mean": st.mean(v["test"]["accuracy"] for v in values),
                    "complete_fit_seconds_median": st.median(v["total_seconds"] for v in values),
                    "threshold_successes": len(first),
                    "first_threshold_seconds_median_if_successful": st.median(first) if first else None,
                    "kappa_mean": st.mean(v["kappa"] for v in values),
                    "kappa_max": max(v["kappa"] for v in values),
                    "quadrature_mean_nll_max_difference": max(
                        v["quadrature_128_256"]["mean_nll_absolute_difference"] for v in values
                    ),
                    "quadrature_mean_gradient_max_difference": max(
                        v["quadrature_128_256"]["mean_gradient_max_absolute_difference"] for v in values
                    ),
                })
    paired = []
    for mode in ["calibrated", "estimated"]:
        for rho in plan["rho"]:
            for n in plan["training_samples"]:
                subset = [r for r in runs if r["rho"] == rho and r["n"] == n]
                for candidate in ["em", "lbfgs"]:
                    ratios, first_ratios, quality, parameter_errors = [], [], [], []
                    for record in subset:
                        m = {r["method"]: r for r in record["results"]}
                        direct, backprop = m[mode + "_" + candidate], m[mode + "_autograd"]
                        ratios.append(backprop["total_seconds"] / direct["total_seconds"])
                        a, b = direct["first_threshold_seconds"], backprop["first_threshold_seconds"]
                        if a is not None and b is not None and a > 0:
                            first_ratios.append(b / a)
                        quality.append(direct["test"]["nll"] - backprop["test"]["nll"])
                        parameter_errors.append(max(
                            abs(a - b) for a, b in zip(
                                direct["w"] + [direct["kappa"]], backprop["w"] + [backprop["kappa"]]
                            )
                        ))
                    paired.append({
                        "mode": mode, "rho_noise": rho, "training_samples": n, "candidate": candidate,
                        "autograd_over_candidate_complete_time_median": st.median(ratios),
                        "common_threshold_successes": len(first_ratios),
                        "autograd_over_candidate_first_time_median": st.median(first_ratios) if first_ratios else None,
                        "candidate_minus_autograd_test_nll_mean": st.mean(quality),
                        "maximum_selected_parameter_difference": max(parameter_errors),
                    })
    return {
        "scope": "all registered synthetic shared-pressure endpoint runs",
        "observed_runs": len(runs), "observed_fits": sum(len(r["results"]) for r in runs),
        "environment": plan["environment"], "rows": rows, "paired_comparisons": paired,
        "oracle": [{
            "rho_noise": rho, "training_samples": n,
            "test_nll_mean": st.mean(r["oracle_test"]["nll"] for r in runs if r["rho"] == rho and r["n"] == n),
            "accuracy_mean": st.mean(r["oracle_test"]["accuracy"] for r in runs if r["rho"] == rho and r["n"] == n),
        } for rho in plan["rho"] for n in plan["training_samples"]],
    }


if __name__ == "__main__":
    result = summarize(sys.argv[1] if len(sys.argv) > 1 else "results")
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "SUMMARY.json")
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))
