import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ORDER = ["original_support_direct", "original_support_adam", "teacher_occupancy_direct", "teacher_occupancy_adam",
         "all_policy_occupancy_bound_direct", "all_policy_occupancy_bound_adam"]
TITLES = {"original_support_direct": "Unweighted support / direct", "original_support_adam": "Unweighted support / Adam",
          "teacher_occupancy_direct": "Teacher occupancy / direct", "teacher_occupancy_adam": "Teacher occupancy / Adam",
          "all_policy_occupancy_bound_direct": "All-policy bound / direct", "all_policy_occupancy_bound_adam": "All-policy bound / Adam"}
FIELDS = ("mean", "pooled_CVaR95", "calls", "J")


def scalar(value):
    return float(value["display"])


def at_least(candidate, parent):
    if candidate.get("exact_rational_identity_sha256") == parent.get("exact_rational_identity_sha256") and candidate.get("exact_rational_identity_sha256") is not None:
        return True
    return candidate.get("lower", scalar(candidate)) >= parent.get("upper", scalar(parent))


def passes(candidate, parent):
    return (at_least(candidate["mean"], parent["mean"])
            and at_least(parent["pooled_CVaR95"], candidate["pooled_CVaR95"])
            and at_least(parent["calls"], candidate["calls"])
            and candidate["J"].get("lower", scalar(candidate["J"])) > parent["J"].get("upper", scalar(parent["J"])))


def figures(fresh_path, schur_path, output):
    output.mkdir(parents=True, exist_ok=True)
    fresh_raw, schur_raw = fresh_path.read_bytes(), schur_path.read_bytes()
    fresh, schur = json.loads(fresh_raw), json.loads(schur_raw)
    statistics = fresh["statistics"]
    cohorts = {"pooled": statistics["metrics"], **statistics["domain_metrics"]}
    labels = [name + suffix for name in ORDER for suffix in ("__base", "__budget_bias")]
    row_titles = [TITLES[name] + suffix for name in ORDER for suffix in ("", " + bias")]
    rows = []
    for cohort, laws in cohorts.items():
        for law, candidates in laws.items():
            for label, metrics in candidates.items():
                row = {"cohort": cohort, "worlds": 512 if cohort == "pooled" else 256, "law": law, "label": label,
                       **{name: scalar(metrics[name]) for name in FIELDS},
                       **{name + "_identity": metrics[name].get("exact_rational_identity_sha256", metrics[name].get("exact", "")) for name in FIELDS},
                       "empirical_all_budgets_e6": passes(metrics, candidates["e6"]),
                       "empirical_all_budgets_zero159": passes(metrics, candidates["zero159"])}
                if cohort == "pooled":
                    for baseline in ("e6", "zero159"):
                        assert row["empirical_all_budgets_" + baseline] == all(statistics["budgets"][law][baseline][label].values())
                rows.append(row)
    with (output / "Hepta_WSP_Fresh512_v2_All_Results_20261225.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42,
                         "font.family": "DejaVu Sans", "axes.titleweight": "bold"})
    figure, axes = plt.subplots(1, 5, figsize=(17.4, 8.5), sharey=True,
                               gridspec_kw={"width_ratios": [1, 1, 1, 1, 0.8]})
    learned = statistics["metrics"]["learned"]
    positions = np.arange(len(labels))
    colors = ["#236d9f" if "direct" in label else "#b55432" for label in labels]
    for axis, field, title, orientation in zip(axes[:4], FIELDS,
            ("Mean gain", "CVaR95 reduction", "Calls reduction", "J gain"), (1, -1, -1, 1), strict=True):
        values = [orientation * (scalar(learned[label][field]) - scalar(learned["zero159"][field])) for label in labels]
        for position, value, color, label in zip(positions, values, colors, labels, strict=True):
            axis.barh(position, value, color=color, alpha=1 if label.endswith("budget_bias") else 0.35, height=0.67)
        axis.axvline(0, color="#333333", linewidth=0.8)
        axis.set_title(title)
        axis.grid(axis="x", alpha=0.18)
        axis.set_axisbelow(True)
        axis.tick_params(axis="x", labelrotation=30)
    axes[0].set_yticks(positions, row_titles)
    axes[0].invert_yaxis()
    gates = np.zeros((len(labels), 3), dtype=int)
    for row_number, label in enumerate(labels):
        for column, cohort in enumerate(("pooled", "iid", "ood")):
            gates[row_number, column] = all(passes(cohorts[cohort][law][label], cohorts[cohort][law][baseline])
                                            for law in ("learned", "independent") for baseline in ("e6", "zero159"))
            axes[4].scatter(column, row_number, s=73, color="#26794e" if gates[row_number, column] else "#b9bfc5",
                            marker="o" if gates[row_number, column] else "x", linewidths=1.4)
    axes[4].set_xticks(range(3), ("Pooled", "IID", "OOD"), rotation=30)
    axes[4].set_xlim(-0.6, 2.6)
    axes[4].set_title("All empirical budgets")
    axes[4].spines["left"].set_visible(False)
    axes[4].tick_params(axis="y", left=False)
    figure.suptitle("Frozen 512-world confirmation: correcting continuation budgets", fontsize=17, x=0.57, y=0.97)
    figure.text(0.32, 0.91, "Bars: learned-law changes relative to the true zero159 parent; larger is better.", fontsize=11)
    figure.text(0.32, 0.875, "Blue: direct solver   |   Brown: 4096-step Adam   |   Light: base   |   Solid: three-bias program", fontsize=10)
    figure.text(0.03, 0.055, "Gate dots require mean, pooled CVaR95, calls and strict J improvement under both laws and both parents.\n"
                "Original-support Adam base/bias are identical, retained as frozen. Primary simultaneous mean/calls bounds: 0/96 positive.\n"
                "Finite generated control worlds; no population CVaR/J or market-PnL claim. Independent review: 540 exact metrics matched.", fontsize=9)
    figure.subplots_adjust(left=0.31, right=0.985, top=0.82, bottom=0.16, wspace=0.28)
    figure.savefig(output / "Hepta_WSP_Fresh512_v2_20261225.png", dpi=200, facecolor="white")
    figure.savefig(output / "Hepta_WSP_Fresh512_v2_20261225.pdf", facecolor="white")
    plt.close(figure)
    probe = schur["result"]["probe"]["labels"]
    names = ["compensated", "uncompensated", "permuted"]
    titles = ["Joint compensation", "Deletion only", "Mismatched compensation"]
    colors = ["#236d9f", "#b55432", "#858e96"]
    values = [probe["minimum_calibration_error__" + name] for name in names]
    figure, axes = plt.subplots(1, 2, figsize=(11, 5))
    for axis, field, title in zip(axes, ("equal_world_logit_MSE", "action_changes"),
                                 ("Four-logit squared error", "Changed original-Actor actions"), strict=True):
        bars = axis.bar(range(3), [value[field] for value in values], color=colors, width=0.6)
        axis.set_xticks(range(3), titles, rotation=14, ha="right")
        axis.set_title(title)
        if field == "equal_world_logit_MSE":
            axis.set_yscale("log")
        axis.bar_label(bars, labels=[format(value[field], ".3g") if field != "action_changes" else str(value[field]) for value in values], padding=4)
        axis.grid(axis="y", alpha=0.18)
        axis.set_axisbelow(True)
    figure.suptitle("Actual E6 readout absorption: neuron 39", fontsize=16)
    figure.text(0.04, 0.025, "48 plans; 32 fixed exposed stress worlds; 14,605 states. Encoder and bias fixed; all four readouts protected.\n"
                "The compensated model still changes 29 actions. This is a mechanism test, not NDU quality admission.", fontsize=9)
    figure.subplots_adjust(left=0.09, right=0.98, top=0.83, bottom=0.29, wspace=0.30)
    figure.savefig(output / "Hepta_WSP_Actual_Schur_20261225.png", dpi=200, facecolor="white")
    figure.savefig(output / "Hepta_WSP_Actual_Schur_20261225.pdf", facecolor="white")
    plt.close(figure)
    manifest = {"schema": "hepta.wsp.figure-inputs.v1", "fresh_public_sha256": hashlib.sha256(fresh_raw).hexdigest(),
                "schur_public_sha256": hashlib.sha256(schur_raw).hexdigest(), "figure_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "CSV_rows": len(rows), "rounding": "Display floats only; authoritative exact identities retained in CSV and source results",
                "production_adoption": False}
    (output / "Hepta_WSP_Figure_Provenance_20261225.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--schur", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    figures(arguments.fresh, arguments.schur, arguments.output)
