"""Plot retained P01 originals; no model execution or synthetic replacement."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
source = ROOT / "Hepta_P01_Chronology_20261228_f83.json"
data = json.loads(source.read_text())
records = data["readback"]["steps"]
scale = 4096 ** 2
if len(records) != 8 or [r["step"] for r in records] != list(range(1, 9)):
    raise ValueError("Original eight-step chronology differs")
rows = []
for r in records:
    row = {k: r[k] for k in ("step", "active_generation", "prediction_q24", "target_q24", "head_word")}
    for key in ("active_objective", "candidate_objective", "integer_objective_improvement", "deployed_loss_so_far", "zero_comparator_loss_so_far"):
        row[key] = int(r[key])
        row[key + "_over_4096_squared"] = int(r[key]) / scale
    if row["active_objective"] - row["candidate_objective"] != row["integer_objective_improvement"]:
        raise ValueError("Retained objective difference does not agree")
    rows.append(row)
csv_path = ROOT / "Hepta_P01_Chronology_20261228_f83.csv"
with csv_path.open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.3), gridspec_kw={"width_ratios": [1, 1.2]})
fig.patch.set_facecolor("#f8fafc")
xs = [r["step"] for r in rows]
improvement = [r["integer_objective_improvement_over_4096_squared"] for r in rows]
axes[0].bar(xs, improvement, color="#237e79", width=.66)
axes[0].set(title="Every edit improves its prefix objective", xlabel="Observed step", ylabel="Objective decrease / 4096²", ylim=(0, 1.25), xticks=xs)
for x, y in zip(xs, improvement):
    axes[0].text(x, y + .045, f"{y:g}", ha="center", fontsize=10)
axes[1].plot([0]+xs, [0]+[r["deployed_loss_so_far_over_4096_squared"] for r in rows], color="#b64436", marker="o", lw=2.3, label="Actual pre-label predictions")
axes[1].plot([0]+xs, [0]+[r["zero_comparator_loss_so_far_over_4096_squared"] for r in rows], color="#315a9b", marker="s", lw=2.1, label="Fixed zero comparator")
axes[1].set(title="Online cumulative loss is still higher", xlabel="Observed step", ylabel="Raw squared loss / 4096²", xticks=[0]+xs, ylim=(0, 14))
axes[1].annotate("12.5", xy=(8, 12.5), xytext=(7.15, 13.05), color="#b64436", weight="bold")
axes[1].annotate("6.5", xy=(8, 6.5), xytext=(7.55, 7.25), color="#315a9b", weight="bold")
axes[1].legend(loc="upper left", frameon=False, fontsize=9)
for ax in axes:
    ax.set_facecolor("white")
    ax.grid(axis="y", alpha=.16)
    ax.set_axisbelow(True)
fig.suptitle("P01: fitting improvement and online usefulness are different claims", fontsize=15, x=.07, ha="left", y=.98, weight="bold")
fig.text(.07, .085, "Original eight-step native control; public synthetic sequence; 0 BP runs; 0 production adoptions.\nThe vertical unit is a display rescaling of retained integer measurements, not an external utility score.", fontsize=9, color="#475569")
fig.subplots_adjust(left=.075, right=.975, bottom=.235, top=.82, wspace=.26)
outputs = [csv_path]
for extension in ("png", "svg"):
    path = ROOT / ("Hepta_P01_Chronology_20261228_f83." + extension)
    fig.savefig(path, dpi=220, facecolor=fig.get_facecolor())
    outputs.append(path)
manifest = {"source_file": source.name, "original_source_sha256": data["source_sha256"], "source_job": data["source_job"], "new_models_or_trials": 0, "display_divisor": scale, "outputs": []}
for path in outputs:
    raw = path.read_bytes()
    manifest["outputs"].append({"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
(ROOT / "Hepta_P01_Figure_Manifest_20261228_f83.json").write_text(json.dumps(manifest, indent=2)+"\n")
print(json.dumps(manifest, indent=2))
