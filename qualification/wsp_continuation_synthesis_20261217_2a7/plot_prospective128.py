"""Plot saved prospective results; no model, training, sampling, or inference."""
import csv
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", type=Path, required=True)
parser.add_argument("--output-dir", type=Path, required=True)
args = parser.parse_args()
ROOT = args.output_dir.resolve()
ROOT.mkdir(parents=True, exist_ok=True)
SOURCE = args.source.resolve()
raw = SOURCE.read_bytes()
result = json.loads(raw)
assert result["statistical_status"]["new_alpha_allocated"] == "0"
arms = ["reference_f32", "v2_f32", "robust_f32", "raw_autograd_f32", "robust_duallaw_gate"]
labels = ["Reference", "Earlier edit", "F32 repair", "Autograd", "Known-law\ngate"]
domains = ["iid", "ood"]
rows = []
for domain in domains:
    for arm in arms:
        record = result["summary"][domain]["arms"][arm]
        for law in ["independent", "learned"]:
            values = record["laws"][law]
            rows.append({"domain": domain, "arm": arm, "law": law,
                         "mean_root_gain": values["mean"],
                         "negative_roots_of_64": values["negative_roots"],
                         "negative_states": values["all_state_negative_count"],
                         "any_law_negative_state_worlds_of_64": record["any_law_any_state_regression_worlds"]})
with (ROOT / "Hepta_F32_Prospective128_20261217.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.labelcolor": "#25324a"})
fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.1), sharex="col")
x = np.arange(len(arms))
width = .36
for column, domain in enumerate(domains):
    by_arm = result["summary"][domain]["arms"]
    ax = axes[0, column]
    for offset, law, color in [(-width/2, "independent", "#247d92"), (width/2, "learned", "#d38935")]:
        vals = [by_arm[arm]["laws"][law]["mean"] for arm in arms]
        bars = ax.bar(x+offset, vals, width, label=law.title()+" law", color=color)
        ax.bar_label(bars, labels=[f"{v:.4f}" for v in vals], fontsize=8, padding=3, rotation=90)
    ax.set_title(f"{domain.upper()}: mean gain relative to parent")
    ax.set_ylabel("Root utility difference")
    ax.set_ylim(0, .031)
    ax.grid(axis="y", alpha=.2)
    ax.set_axisbelow(True)
    if column == 0:
        ax.legend(frameon=False, fontsize=9, loc="upper left")
    ax = axes[1, column]
    negatives = [by_arm[arm]["laws"]["independent"]["negative_roots"] for arm in arms]
    assert negatives == [by_arm[arm]["laws"]["learned"]["negative_roots"] for arm in arms]
    worlds = [by_arm[arm]["any_law_any_state_regression_worlds"] for arm in arms]
    for offset, vals, label, color in [(-width/2, negatives, "Worse at the root (both laws)", "#b14d49"),
                                      (width/2, worlds, "Worse at any state (either law)", "#9ba8bc")]:
        bars = ax.bar(x+offset, vals, width, label=label, color=color)
        ax.bar_label(bars, padding=3, fontsize=9)
    ax.set_title(f"{domain.upper()}: worlds with a regression")
    ax.set_ylabel("Worlds out of 64")
    ax.set_ylim(0, 64)
    ax.set_xticks(x, labels)
    ax.grid(axis="y", alpha=.2)
    ax.set_axisbelow(True)
    if column == 0:
        ax.legend(frameon=False, fontsize=8, loc="upper left")
fig.suptitle("Fixed F32 candidates on 128 new worlds", fontsize=18, fontweight="bold", y=.99)
fig.text(.5, .945, "Positive means coexist with losses. The known-law gate has additional information.", ha="center", fontsize=11)
fig.text(.025, .018, "Prospective exploratory comparison; alpha = 0; no confidence or deployment claim.\n"
         "F32 parameter storage with the original FP64 Actor. The gate is a policy mechanism, not a new checkpoint.", fontsize=9, color="#47536a")
fig.tight_layout(rect=[0, .065, 1, .925], h_pad=2.2, w_pad=2)
for extension in ["png", "pdf"]:
    fig.savefig(ROOT / f"Hepta_F32_Prospective128_20261217.{extension}", dpi=180, facecolor="white")
plt.close(fig)
(ROOT / "PLOT_PROVENANCE.json").write_text(json.dumps({
    "source_sha256": hashlib.sha256(raw).hexdigest(),
    "raw_scientific_result_sha256": result["raw_result_sha256"],
    "source": str(SOURCE), "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "new_scientific_calls": 0,
    "values": rows
}, indent=2) + "\n")
print(json.dumps({"files": [f"Hepta_F32_Prospective128_20261217.{ext}" for ext in ["png", "pdf", "csv"]],
                  "source_sha256": hashlib.sha256(raw).hexdigest(), "new_scientific_calls": 0}))
