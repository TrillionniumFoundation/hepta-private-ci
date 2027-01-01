"""Plot all saved T7 families and actual costs; perform no model evaluation."""
import hashlib
import json
from pathlib import Path
import tarfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch


ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "t7/local/t7_local_raw_results.tar.gz"
EXPECTED = "c9c9388edc57fe4f103e741309e25ca2347248d08c224566399afde37cb70f2b"
if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != EXPECTED:
    raise ValueError("The original T7 artifact identity changed")
with tarfile.open(ARCHIVE, "r:gz") as archive:
    result = json.load(archive.extractfile("results/RESULT.json"))

arms = ["fixed_unconditional", "fixed_monotone_gate", "monotone_backtracking"]
labels = ["Fixed\nunconditional", "Fixed\nmonotone gate", "Adaptive\nbacktracking"]
rows = result["families"]
gaps = [r["arms"][arms[2]]["assessment_ndu"] - r["arms"][arms[1]]["assessment_ndu"] for r in rows]
costs = [result["arms"][arm] for arm in arms]
values = {
    "source_artifact_sha256": EXPECTED,
    "source_freeze_commit": "d03960646fbb1b00f2a7a54b13c453dc74e1c603",
    "execution_mode": "local-bounded",
    "scope": result["scope"],
    "families": [{"seed": row["seed"], "catalog": row["catalog"],
                  "adaptive_minus_fixed_gate_assessment_ndu": gap}
                 for row, gap in zip(rows, gaps)],
    "arms": {arm: {key: result["arms"][arm][key] for key in
                    ("native_calls", "accepted_proposals", "accepted_objective_decreases",
                     "rejected_proposals", "training_cpu_seconds_including_all_diagnostics",
                     "training_wall_seconds_including_all_diagnostics", "mean_assessment_gain")}
             for arm in arms},
    "statistics_are_complete_catalog_descriptions": True,
    "confidence_intervals_or_population_inference": False,
    "model_evaluations_in_this_plot": 0,
    "native_calls_in_this_plot": 0,
}
destination = ROOT / "figures"
destination.mkdir(exist_ok=True)
(destination / "T7_SOURCE_VALUES.json").write_text(json.dumps(values, indent=2, sort_keys=True) + "\n")

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                     "svg.hashsalt": "hepta-t7-d0396064",
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.labelcolor": "#223047", "text.color": "#162238",
                     "xtick.color": "#42516a", "ytick.color": "#42516a"})
fig = plt.figure(figsize=(15, 9), facecolor="#f7f9fc")
grid = fig.add_gridspec(2, 2, left=.075, right=.965, top=.82, bottom=.22, hspace=.62, wspace=.28)
ax = fig.add_subplot(grid[0, :])
colors = ["#187f8c" if row["catalog"]["q_denominator"] == 64 else "#485fb0" for row in rows]
ax.bar(range(1, 25), [g * 1e9 for g in gaps], color=colors, width=.67)
ax.set_xticks(range(1, 25), [str(row["seed"])[-3:] for row in rows], fontsize=9)
ax.set_xlim(.25, 24.75)
ax.set_ylim(0, max(gaps) * 1e9 * 1.25)
ax.set_xlabel("Family seed suffix (277001–277024); every constructed family retained")
ax.set_ylabel("Assessment NDU difference\n(×10⁻⁹)")
ax.set_title("A  Adaptive minus fixed gate: positive in all 24 families", loc="left", fontweight="bold", pad=14)
for separator in (8.5, 16.5):
    ax.axvline(separator, color="#b5c0cf", lw=.8, ls="--")
ax.legend(handles=[Patch(facecolor="#187f8c", label="q = 1/64"),
                   Patch(facecolor="#485fb0", label="q = 1/32")], frameon=False, ncol=2, loc="upper left")
ax.grid(axis="y", color="#dce2ea", lw=.6, alpha=.8)
ax.set_axisbelow(True)

ax = fig.add_subplot(grid[1, 0])
accepted = [2 * (c["accepted_proposals"] - c["accepted_objective_decreases"]) for c in costs]
declined = [2 * c["accepted_objective_decreases"] for c in costs]
rejected = [2 * c["rejected_proposals"] for c in costs]
ax.bar(range(3), accepted, color="#187f8c", width=.58, label="Accepted, no recorded decline")
ax.bar(range(3), declined, bottom=accepted, color="#c56668", width=.58, label="Accepted decline < −10⁻¹²")
bottom = [a + b for a, b in zip(accepted, declined)]
ax.bar(range(3), rejected, bottom=bottom, color="#dfa44e", width=.58, label="Rejected proposal")
for index, c in enumerate(costs):
    ax.text(index, c["native_calls"] + 70, f'{c["native_calls"]:,}', ha="center", fontweight="bold")
ax.set_xticks(range(3), labels)
ax.set_ylim(0, 2850)
ax.set_ylabel("Actual HIA scalar update calls")
ax.set_title("B  Rejected candidates still consume native calls", loc="left", fontweight="bold", pad=14)
ax.legend(frameon=False, fontsize=8, loc="upper right")
ax.grid(axis="y", color="#dce2ea", lw=.6)
ax.set_axisbelow(True)

ax = fig.add_subplot(grid[1, 1])
cpu = [c["training_cpu_seconds_including_all_diagnostics"] for c in costs]
ax.bar(range(3), cpu, color=["#8997af", "#485fb0", "#187f8c"], width=.58)
for index, value in enumerate(cpu):
    ax.text(index, value + .45, f"{value:.3f} s", ha="center", fontweight="bold")
ax.set_xticks(range(3), labels)
ax.set_ylim(0, max(cpu) * 1.24)
ax.set_ylabel("CPU seconds, all 24 fits per arm")
ax.set_title("C  Actual local cost, including diagnostics", loc="left", fontweight="bold", pad=14)
ax.grid(axis="y", color="#dce2ea", lw=.6)
ax.set_axisbelow(True)

fig.text(.075, .955, "Interior-peak mechanism: extra precision has a cost", fontsize=22, fontweight="bold")
fig.text(.075, .91, "24 complete designed families  •  72 fits  •  one local bounded run  •  4,458 native Q32 calls", fontsize=12, color="#53627a")
fig.text(.075, .075, "Mean assessment advantage over fixed gate: 7.6903 × 10⁻¹⁰; native-call ratio: 4.385×.\n"
         "Known finite model, tied scalar policy, three-point jitter support. Host forward/gradient; no full-lifecycle net-benefit claim.\n"
         "Source freeze d0396064; complete original artifact c9c9388e…; all fits saved before assessment generation.",
         fontsize=9, color="#53627a", linespacing=1.5)
fig.savefig(destination / "t7_precision_and_cost.png", dpi=170, facecolor=fig.get_facecolor())
svg_path = destination / "t7_precision_and_cost.svg"
fig.savefig(svg_path, facecolor=fig.get_facecolor(), metadata={"Date": None})
svg_path.write_text("\n".join(line.rstrip() for line in svg_path.read_text().splitlines()) + "\n")
plt.close(fig)
print(json.dumps({"figures": ["t7_precision_and_cost.png", "t7_precision_and_cost.svg"],
                  "source_values": "T7_SOURCE_VALUES.json", "native_calls": 0, "model_evaluations": 0}))
