"""Independent descriptive reanalysis of the authors' released binary outcomes.

No model or simulator is executed. The input CSVs remain external reference
material; only this analysis, provenance and aggregate results are published.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


METHODS = ("original", "protected", "unprotected", "pixel")


def read_rows(path: Path) -> list[dict]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def paired(a: np.ndarray, b: np.ndarray) -> dict:
    assert a.shape == b.shape and set(np.unique(a)) <= {0, 1}
    assert set(np.unique(b)) <= {0, 1}
    return {
        "n": int(a.size),
        "original_successes": int(b.sum()),
        "edited_successes": int(a.sum()),
        "gained": int(((a == 1) & (b == 0)).sum()),
        "lost": int(((a == 0) & (b == 1)).sum()),
        "retained": int(((a == 1) & (b == 1)).sum()),
        "net_percentage_points": float(100 * (a - b).mean()),
    }


def transfer_analysis(path: Path) -> dict:
    rows = read_rows(path)
    keys = ("model", "task", "start", "seed", "condition", "input")
    assert len(rows) == 592
    assert len({tuple(row[k] for k in keys) for row in rows}) == len(rows)
    panels = []
    for model, condition in sorted({(r["model"], r["condition"]) for r in rows}):
        selected = [r for r in rows if (r["model"], r["condition"]) == (model, condition)]
        by_key = {(int(r["task"]), int(r["start"]), int(r["seed"]), r["input"]): r for r in selected}
        starts = sorted({k[:3] for k in by_key})
        assert set(k[-1] for k in by_key) == {condition, "clean"}
        assert len(by_key) == 2 * len(starts)
        data = {
            method: {
                inp: np.array([int(by_key[(*k, inp)][method]) for k in starts], dtype=np.int64)
                for inp in (condition, "clean")
            }
            for method in METHODS
        }
        tasks = sorted({k[0] for k in starts})
        task_ids = np.array([k[0] for k in starts])
        methods = {}
        for method in METHODS[1:]:
            changed = paired(data[method][condition], data["original"][condition])
            clean = paired(data[method]["clean"], data["original"]["clean"])
            both = paired(
                data[method][condition] * data[method]["clean"],
                data["original"][condition] * data["original"]["clean"],
            )
            task_effects = np.array([
                (data[method][condition] - data["original"][condition])[task_ids == task].mean()
                for task in tasks
            ])
            # All paired starts are kept together within each sampled task.
            rng = np.random.default_rng(2026122501)
            draws = rng.choice(task_effects, (20_000, len(tasks))).mean(axis=1)
            changed["task_cluster_percentile95_pp"] = (100 * np.quantile(draws, [0.025, 0.975])).tolist()
            changed["task_counts"] = {
                "up": int((task_effects > 0).sum()),
                "tied": int((task_effects == 0).sum()),
                "down": int((task_effects < 0).sum()),
            }
            methods[method] = {
                "changed": changed,
                "clean": clean,
                "both_inputs": both,
                "posthoc_sample_preservation_gate": changed["gained"] > changed["lost"] and clean["lost"] == 0,
            }
        panels.append({"model": model, "condition": condition, "tasks": len(tasks), "methods": methods})
    protected = [p["methods"]["protected"] for p in panels]
    return {
        "panels": panels,
        "protected_summary": {
            "panels": len(panels),
            "net_changed_improvement": sum(p["changed"]["net_percentage_points"] > 0 for p in protected),
            "net_clean_decline": sum(p["clean"]["net_percentage_points"] < 0 for p in protected),
            "at_least_one_original_clean_success_lost": sum(p["clean"]["lost"] > 0 for p in protected),
            "positive_changed_gain_and_zero_original_clean_losses": sum(p["posthoc_sample_preservation_gate"] for p in protected),
        },
    }


def rotation_analysis(path: Path) -> dict:
    rows = read_rows(path)
    assert len(rows) == 1200
    methods = ("source", "angle_matched", "matched", "modified")
    result = {}
    for name, predicate in (("rotated", lambda r: int(r["degrees"]) != 0), ("clean", lambda r: int(r["degrees"]) == 0)):
        selected = [row for row in rows if predicate(row)]
        baseline = np.array([int(row["original"]) for row in selected], dtype=np.int64)
        result[name] = {method: paired(np.array([int(row[method]) for row in selected], dtype=np.int64), baseline) for method in methods}
    return result


def make_plot(result: dict, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    panels = result["transfer"]["panels"]
    labels = [f'{p["model"]}\n{p["condition"]}' for p in panels]
    gains = [p["methods"]["protected"]["changed"]["gained"] for p in panels]
    losses = [-p["methods"]["protected"]["changed"]["lost"] for p in panels]
    clean_losses = [-p["methods"]["protected"]["clean"]["lost"] for p in panels]
    x = np.arange(len(panels))
    fig, ax = plt.subplots(figsize=(12, 5.6), layout="constrained")
    ax.bar(x - 0.24, gains, width=0.24, color="#14806c", label="Changed-input gains")
    ax.bar(x, losses, width=0.24, color="#e9a13a", label="Changed-input losses")
    ax.bar(x + 0.24, clean_losses, width=0.24, color="#b4374e", label="Original clean successes lost")
    ax.axhline(0, color="#333333", linewidth=0.8)
    ax.set_xticks(x, labels, fontsize=8)
    ax.set_ylabel("Paired success counts; losses shown below zero")
    ax.set_title("WSP4VLA protected edits: net gains can coexist with retained-task losses")
    ax.legend(loc="upper right", frameon=False)
    ax.spines[["right", "top"]].set_visible(False)
    fig.savefig(path, dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    result = {
        "schema": "wsp4vla-independent-released-outcome-analysis-v1",
        "source_commit": "d3696207de5e49d9a8e63f15f443beb96e433306",
        "source_repository": "https://github.com/DSBA-Lab/WSP4VLA",
        "scope": {
            "posthoc_author_data_reanalysis": True,
            "new_robot_rollouts": 0,
            "new_model_inference": 0,
            "new_weight_edits": 0,
            "bootstrap_unit": "task, retaining all paired starts for a condition",
            "uncertainty_excluded": ["LLM session variability", "calibration reruns", "unobserved tasks"],
            "gate_is_posthoc_descriptive_not_preregistered": True,
            "panels_share_tasks_do_not_treat_as_independent_replicates": True,
        },
        "inputs": {name: hashlib.sha256((args.source / name).read_bytes()).hexdigest() for name in ("transfer.csv", "rotation.csv")},
        "transfer": transfer_analysis(args.source / "transfer.csv"),
        "rotation": rotation_analysis(args.source / "rotation.csv"),
    }
    (args.output / "INDEPENDENT_COUNTS.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    make_plot(result, args.output / "WSP4VLA_Paired_Gains_Losses_20261225.png")
    print(json.dumps(result["transfer"]["protected_summary"], indent=2))


if __name__ == "__main__":
    main()
