"""Aggregate the complete renewal panel, retaining unsuccessful thresholds."""

import json
from pathlib import Path
import statistics as st
import sys


def summarize(path):
    path = Path(path)
    plan = json.loads((path/"plan.json").read_text())
    runs = [json.loads(f.read_text()) for f in sorted(path.glob("seed_*.json"))]
    expected = {(s, a) for s in plan["seeds"] for a in plan["persistence"]}
    if {(r["seed"], r["true_alpha"]) for r in runs} != expected or len(runs) != len(expected):
        raise ValueError("incomplete or duplicate panel")
    rows, paired = [], []
    for alpha in plan["persistence"]:
        subset = [r for r in runs if r["true_alpha"] == alpha]
        for method in plan["methods"]:
            values = []
            for run in subset:
                matches = [r for r in run["results"] if r["method"] == method]
                if len(matches) != 1:
                    raise ValueError("missing or duplicate method")
                values.append(matches[0])
            first = [v["first_threshold_seconds"] for v in values if v["first_threshold_seconds"] is not None]
            rows.append(dict(
                true_alpha=alpha, method=method, seeds=len(values),
                test_nll_mean=st.mean(v["test"]["nll"] for v in values),
                test_nll_std=st.stdev(v["test"]["nll"] for v in values),
                accuracy_mean=st.mean(v["test"]["accuracy"] for v in values),
                complete_seconds_median=st.median(v["complete_seconds"] for v in values),
                threshold_successes=len(first),
                first_threshold_seconds_median=st.median(first) if first else None,
                fitted_alpha_mean=st.mean(v["alpha"] for v in values),
                fitted_kappa_mean=st.mean(v["kappa"] for v in values),
                fitted_kappa_max=max(v["kappa"] for v in values),
                resolution_mean_nll_max=max(v["resolution_128_256"]["mean_nll_difference"] for v in values),
                resolution_mean_gradient_max=max(v["resolution_128_256"]["mean_gradient_max_difference"] for v in values),
            ))
        for method in ["renewal_em", "renewal_lbfgs", "static_em"]:
            ratios, first_ratios, quality, differences = [], [], [], []
            for run in subset:
                values = {v["method"]: v for v in run["results"]}
                candidate, bp = values[method], values["renewal_autograd"]
                ratios.append(bp["complete_seconds"]/candidate["complete_seconds"])
                quality.append(candidate["test"]["nll"]-bp["test"]["nll"])
                a, b = candidate["first_threshold_seconds"], bp["first_threshold_seconds"]
                if a is not None and b is not None and a > 0:
                    first_ratios.append(b/a)
                differences.append(max(abs(a-b) for a, b in zip(
                    candidate["w"]+[candidate["kappa"], candidate["alpha"]],
                    bp["w"]+[bp["kappa"], bp["alpha"]],
                )))
            paired.append(dict(
                true_alpha=alpha, candidate=method, same_model=method != "static_em",
                autograd_over_candidate_complete_time_median=st.median(ratios),
                common_threshold_successes=len(first_ratios),
                autograd_over_candidate_first_time_median=st.median(first_ratios) if first_ratios else None,
                candidate_minus_autograd_nll_mean=st.mean(quality),
                maximum_selected_parameter_difference=max(differences),
            ))
    return dict(
        scope=plan["scope"], observed_panels=len(runs),
        observed_fits=sum(len(r["results"]) for r in runs), environment=plan["environment"],
        rows=rows, paired_comparisons=paired,
        oracle=[dict(true_alpha=a, test_nll_mean=st.mean(
            r["oracle_test"]["nll"] for r in runs if r["true_alpha"] == a))
                for a in plan["persistence"]],
    )


if __name__ == "__main__":
    value = summarize(sys.argv[1] if len(sys.argv) > 1 else "results")
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "SUMMARY.json")
    out.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")
    print(json.dumps(value, indent=2, allow_nan=False))
