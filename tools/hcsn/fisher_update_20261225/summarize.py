"""Summarize every frozen optimizer pair without selecting seeds or starts."""
import hashlib
import json
from pathlib import Path
import statistics

HERE = Path(__file__).resolve().parent


def run():
    source = HERE / "RESULTS_CPU2.json"
    panel = json.loads(source.read_text())
    assert panel["complete"] and len(panel["runs"]) == 32
    pairs = {}
    for row in panel["runs"]:
        key = (row["seed"], row["n"], row["initialization"])
        group = pairs.setdefault(key, {})
        assert row["method"] not in group
        group[row["method"]] = row
    comparisons = []
    for (seed, count, initial), rows in sorted(pairs.items()):
        a, f = rows["analytic_lbfgsb"], rows["explicit_fisher"]
        assert a["data_sha256"] == f["data_sha256"]
        assert not any(r.get("failure") or r.get("validation_failure") for r in (a, f))
        comparisons.append({
            "seed": seed, "n": count, "initialization": initial,
            "fisher_over_lbfgsb_wall": f["training_seconds"] / a["training_seconds"],
            "fisher_over_lbfgsb_cpu": f["training_cpu_seconds"] / a["training_cpu_seconds"],
            "objective_absolute_difference": abs(f["objective"] - a["objective"]),
            "test_nll_difference": f["test"]["nll"] - a["test"]["nll"],
            "test_accuracy_difference": f["test"]["accuracy"] - a["test"]["accuracy"],
        })
    aggregates = []
    for count in (64, 256):
        for method in ("analytic_lbfgsb", "explicit_fisher"):
            rows = [r for r in panel["runs"] if r["n"] == count and r["method"] == method]
            aggregates.append({
                "n": count, "method": method, "runs": len(rows),
                "test_nll_mean": statistics.mean(r["test"]["nll"] for r in rows),
                "test_brier_mean": statistics.mean(r["test"]["brier"] for r in rows),
                "test_accuracy_mean": statistics.mean(r["test"]["accuracy"] for r in rows),
                "training_seconds_median": statistics.median(r["training_seconds"] for r in rows),
                "training_cpu_seconds_median": statistics.median(r["training_cpu_seconds"] for r in rows),
                "full_filter_attempts_median": statistics.median(r["full_filter_attempts"] for r in rows),
                "selected_projected_gradient_max": max(r["observed_projected_gradient"] for r in rows),
                "linear_solves_total": sum(r.get("linear_solves", 0) for r in rows),
            })
    wall = [r["fisher_over_lbfgsb_wall"] for r in comparisons]
    cpu = [r["fisher_over_lbfgsb_cpu"] for r in comparisons]
    summary = {
        "schema": "hcsn.explicit_fisher.summary.v1", "fits": 32, "pairs": 16,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "complete": True, "execution_or_validation_failures": 0,
        "wall_cap_overruns": sum(r["wall_cap_overrun"] for r in panel["runs"]),
        "fisher_faster_pairs": sum(r < 1 for r in wall),
        "fisher_over_lbfgsb_wall_median": statistics.median(wall),
        "fisher_over_lbfgsb_wall_range": [min(wall), max(wall)],
        "fisher_over_lbfgsb_cpu_median": statistics.median(cpu),
        "objective_absolute_difference_max": max(r["objective_absolute_difference"] for r in comparisons),
        "test_nll_absolute_difference_max": max(abs(r["test_nll_difference"]) for r in comparisons),
        "test_accuracy_absolute_difference_max": max(abs(r["test_accuracy_difference"]) for r in comparisons),
        "formal_panel_elapsed_seconds": panel["elapsed_seconds"],
        "aggregation": "Each n-method has four data seeds and two starts. Paired ratios precede aggregation. Starts share data; 16 pairs are not 16 independent datasets.",
        "aggregates": aggregates, "paired_comparisons": comparisons,
    }
    (HERE / "SUMMARY_CPU2.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("aggregates", "paired_comparisons")}, indent=2))


if __name__ == "__main__":
    run()
