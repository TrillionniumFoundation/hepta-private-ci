"""Audit stored fresh predictions and report every frozen ingress arm.

This analysis does not refit parameters, select a different model, or rerun the
physical network. Run with one BLAS thread, matching the recorded experiment.
"""

import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "ingress_edit"))
import engine as E


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    base = ROOT / "ingress_edit_results"
    fit_dir, fresh_dir = base / "fit_attempt_01", base / "fresh_attempt_01"
    out = base / "analysis_attempt_01"
    out.mkdir(exist_ok=False)
    fit = json.loads((fit_dir / "FIT.json").read_text())
    fresh = json.loads((fresh_dir / "EVALUATION.json").read_text())
    assert fit["complete"] and fresh["complete"]
    assert fresh["fit_commit"] == "5b6aec2971b1a75e3132296e32867f23453e79c4"
    rows, zero_rows = fresh["rows"], []
    checks = 0
    for row in rows:
        archive = fresh_dir / row["artifact"]
        assert E.sha(archive) == row["sha256"]
        with np.load(archive, allow_pickle=False) as z:
            features, prediction, query, target = [z[k] for k in
                ("features32", "prediction32", "query32", "target64")]
        selected = next(r for r in fit["records"]
                        if r["seed"] == row["seed"] and r["method"] == row["method"])
        model = selected.get("selected_artifact", selected.get("artifact"))
        with np.load(fit_dir / model, allow_pickle=False) as z:
            replay = E.design(features, query, z["center32"], z["scale32"]) @ z["weights32"]
        assert np.array_equal(replay, prediction), row
        calculated = E.metrics(prediction, target, query)
        for key, value in calculated.items():
            assert row[key] == value, (row, key, value)
        with np.load(fresh_dir / f"{row['seed']}_{row['distribution']}_data.npz", allow_pickle=False) as z:
            assert np.array_equal(target, z["y"])
            assert np.array_equal(query, z["x"][:, -1, 4].astype(np.float32))
        assert row["logical_cross_payload_bytes"] == 24 * ((40 + row["stride"] - 1) // row["stride"])
        assert row["mass_error"] <= 1e-4 and row["minimum_state"] >= -1e-7
        checks += 10
        if row["method"] == "frozen" and row["stride"] == 1:
            zero_rows.append({"seed": row["seed"], "distribution": row["distribution"],
                              **E.metrics(np.zeros(len(target)), target, query)})
    assert len(rows) == 192 and len(zero_rows) == 12
    methods = ("frozen", "program16", "random16", "adjoint16")
    aggregates = []
    for dist in ("id", "ood"):
        for method in methods:
            for stride in (1, 2, 4, 8):
                group = [r for r in rows if (r["distribution"], r["method"], r["stride"]) == (dist, method, stride)]
                assert len(group) == 6
                aggregates.append({"distribution": dist, "method": method, "stride": stride,
                    "logical_cross_payload_bytes": group[0]["logical_cross_payload_bytes"],
                    "mean_mse": statistics.mean(r["mse"] for r in group),
                    "mean_a_mse": statistics.mean(r["a_mse"] for r in group),
                    "mean_b_mse": statistics.mean(r["b_mse"] for r in group),
                    "best_seed_mse": min(r["mse"] for r in group),
                    "worst_seed_mse": max(r["mse"] for r in group)})
    comparisons = []
    for row in (r for r in rows if r["stride"] == 1 and r["method"] != "frozen"):
        baseline = next(r for r in rows if r["seed"] == row["seed"]
                        and r["distribution"] == row["distribution"]
                        and r["method"] == "frozen" and r["stride"] == 1)
        comparisons.append({"seed": row["seed"], "distribution": row["distribution"],
            "method": row["method"], "mse_delta": row["mse"] - baseline["mse"],
            "a_mse_delta": row["a_mse"] - baseline["a_mse"],
            "b_mse_delta": row["b_mse"] - baseline["b_mse"],
            "fresh_b_within_development_tolerance": row["b_mse"] <= baseline["b_mse"] + .005})
    costs = []
    for method in methods[1:]:
        group = [r for r in fit["records"] if r["method"] == method]
        costs.append({"method": method, "candidates": sum(r["candidate_count"] for r in group),
                      "wall_seconds": sum(r["wall_seconds"] for r in group),
                      "cpu_seconds": sum(r["cpu_seconds"] for r in group),
                      **{k: sum(r["counts"][k] for r in group) for k in group[0]["counts"]}})
    write_csv(out / "all_fresh_scores.csv", rows)
    write_csv(out / "aggregate_scores.csv", aggregates)
    write_csv(out / "all_retention_comparisons.csv", comparisons)
    write_csv(out / "zero_predictor.csv", zero_rows)
    write_csv(out / "search_costs.csv", costs)
    E.write_json(out / "AUDIT.json", {"checks": checks, "rows": len(rows), "failures": 0,
        "bitwise_prediction_replays": 192, "refits": 0, "physical_forward_replays": 0,
        "qualifications": "Stored feature-to-head arithmetic and metrics; not a new dynamics proof.",
        "all_same_stride_mse_improvements": all(r["mse_delta"] < 0 for r in comparisons),
        "fresh_retention_failures": [r for r in comparisons if not r["fresh_b_within_development_tolerance"]],
        "maximum_fresh_mass_error": max(r["mass_error"] for r in rows),
        "statistics_scope": "Descriptive arithmetic mean across six fixed initializations; no population significance claim.",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"frozen": "#607080", "program16": "#8054b0", "random16": "#167b65", "adjoint16": "#b35235"}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), constrained_layout=True)
    for ax, dist in zip(axes, ("id", "ood")):
        for method in methods:
            group = sorted([r for r in aggregates if r["method"] == method and r["distribution"] == dist], key=lambda r: r["logical_cross_payload_bytes"])
            ax.plot([r["logical_cross_payload_bytes"] for r in group], [r["mean_mse"] for r in group], marker="o", label=method, color=colors[method])
        zero = statistics.mean(r["mse"] for r in zero_rows if r["distribution"] == dist)
        ax.axhline(zero, color="#999999", linestyle="--", linewidth=1, label="zero prediction")
        ax.set(title=("ID" if dist == "id" else "OOD amplitude x1.5"), xlabel="Logical cross-Cell payload / episode (bytes)", ylabel="Mean squared error (six initializations)", xscale="log", yscale="log")
        ax.set_xticks([120, 240, 480, 960], [120, 240, 480, 960])
        ax.grid(alpha=.18)
    axes[1].legend(fontsize=8, loc="upper right")
    fig.suptitle("Reducing message frequency without retraining breaks the frozen readout", fontsize=12)
    fig.savefig(out / "message_frequency_failure.png", dpi=180)
    fig.savefig(out / "message_frequency_failure.svg")
    plt.close(fig)
    print(json.dumps({"completed": True, "checks": checks, "retention_failures": sum(not r["fresh_b_within_development_tolerance"] for r in comparisons)}))


if __name__ == "__main__":
    main()
