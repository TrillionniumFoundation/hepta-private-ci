"""Summarize the frozen context-gate evaluation without fitting or selection."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def main():
    path = HERE / "context_evaluation/EVALUATION.json"
    evaluation = json.loads(path.read_text())
    verification = json.loads((HERE / "context_evaluation_verification.json").read_text())
    if not verification["passed"]:
        raise ArithmeticError("Evaluation verification did not pass")
    rows = evaluation["rows"]
    conditions = list(dict.fromkeys(r["condition"] for r in rows))
    arms = list(dict.fromkeys(r["arm"] for r in rows))
    seeds = sorted({r["seed"] for r in rows})
    summary = evaluation["summary"]
    with (HERE / "context_summary.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=["condition", "arm", "variant", "mse", "nmse"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(summary)
    table = {a: {c: next(r["mse"] for r in summary if
                           (r["arm"], r["condition"], r["variant"]) == (a, c, "context_gate"))
                 for c in conditions} for a in arms}
    per_seed = {}
    for arm in arms:
        per_seed[arm] = {
            c: [float(np.mean([r["mse"] for r in rows if (r["arm"], r["condition"], r["seed"], r["variant"])
                               == (arm, c, seed, "context_gate")])) for seed in seeds]
            for c in conditions}
    comparisons = []
    for comparator in arms[1:]:
        for c in conditions:
            difference = np.array(per_seed["hcsn"][c]) - per_seed[comparator][c]
            comparisons.append({"comparator": comparator, "condition": c,
                                "paired_seed_mean_mse_differences": difference.tolist(),
                                "mean_difference": float(difference.mean()),
                                "hcsn_wins_of_six": int((difference < 0).sum())})
    timing = {}
    for arm in arms:
        r = [r for r in rows if r["arm"] == arm and r["variant"] == "linear_cap_1000"]
        timing[arm] = {c: float(np.median([v["encoder_seconds"] for v in r if v["condition"] == c]))
                       for c in conditions}
    fit = json.loads((HERE / "context_evaluation/FIT.json").read_text())
    result = {
        "evaluation_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "new_fit_performed": False, "evaluations": len(rows), "encoder_calls": evaluation["encoder_calls"],
        "statistical_unit": "six encoder seeds paired over two holdout populations; seven conditions share episodes",
        "independent_observations_not_claimed": len(rows),
        "mse_context_gate": table, "paired_comparisons": comparisons,
        "median_encoder_seconds_per_512_episodes": timing,
        "prior_head_fit_seconds_excluding_previously_incurred_feature_extraction": fit["seconds_after_imports"],
        "evaluation_seconds": evaluation["seconds"],
        "feature_dimensions": 24, "linear_coefficients": 25, "context_coefficients": 50,
        "hidden_training_steps": 0, "conditional_raw_feature_slope_budget": 1000,
        "interpretation": [
            "Observable query is the supplied last input channel; it is not a label or test-time fitted quantity.",
            "Context expansion changes architecture and doubles readout coefficients; it is offered to every arm.",
            "Low test error demonstrates this task-specific readout repair, not universal representation superiority.",
            "The whole evaluation is NumPy CPU and does not establish GPU speed, energy, or multimodal quality.",
            "Verifier reconstructs head arithmetic and saved feature integrity, not an independent PDE trajectory.",
        ],
    }
    (HERE / "CONTEXT_ANALYSIS.json").write_text(json.dumps(result, indent=2) + "\n")
    text = ["# Sealed context-gate evaluation\n",
            "No candidate was refitted or reselected. All nine arms and seven conditions are retained.\n",
            "| Arm | " + " | ".join(conditions) + " |",
            "|---|" + "---:|" * len(conditions)]
    for a in arms:
        text.append("| " + a + " | " + " | ".join(f"{table[a][c]:.8g}" for c in conditions) + " |")
    text += ["", "Values are mean MSE over six initialization seeds and two shared test populations.",
             "There are 1,512 head rows, not 1,512 independent replications.", "",
             "## Paired HCSN wins across six seeds", "",
             "| Control | " + " | ".join(conditions) + " |",
             "|---|" + "---:|" * len(conditions)]
    for a in arms[1:]:
        counts = [next(r["hcsn_wins_of_six"] for r in comparisons if (r["comparator"], r["condition"]) == (a, c)) for c in conditions]
        text.append("| " + a + " | " + " | ".join(f"{n}/6" for n in counts) + " |")
    text += ["", "These are descriptive paired counts. No multiple-comparison significance claim is made.", ""]
    (HERE / "CONTEXT_RESULTS.md").write_text("\n".join(text))
    print(json.dumps({"head_rows": len(rows), "encoder_calls": evaluation["encoder_calls"],
                      "fit_seconds_excluding_features": fit["seconds_after_imports"]}, indent=2))


if __name__ == "__main__":
    main()
