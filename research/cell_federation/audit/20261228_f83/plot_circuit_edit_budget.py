"""Exact evaluation of a reviewed tracking bound; zero model or owner runs."""
import csv
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
STEM = "Hepta_Circuit_Edit_Budget_20261228_f83"
Q = 2 ** 24
KAPPA = F(111, 128)
GAP = 1 - KAPPA
EPSILON = F(197, 4 * Q)
INITIAL = F(1, 2)
TARGET = F(1, 16)
H, P = 2, 1

def steady(delay, drift_words):
    block = H + delay
    coefficient = F(block + P, 1) / GAP + F(block, 1) / GAP ** 2
    return EPSILON / GAP + coefficient * F(drift_words, Q)

def cap(delay, blocks):
    block = H + delay
    coefficient = F(block + P, 1) / GAP + F(block, 1) / GAP ** 2
    a = KAPPA ** blocks
    r_cap = min(TARGET, (TARGET - a * INITIAL) / (1 - a))
    bound = (r_cap - EPSILON / GAP) / coefficient
    return bound if bound >= 0 else None

curves, rows = [], []
for drift in (0, 144, 200, 288):
    plateau = steady(2, drift)
    points = []
    for k in range(25):
        envelope = plateau + KAPPA ** k * max(INITIAL - plateau, F(0))
        points.append({"coverage_blocks": k, "state_transitions": 4 * k,
                       "bound_exact": str(envelope), "bound_float": float(envelope),
                       "meets_target": envelope <= TARGET})
        rows.append({"series": "envelope", "delay": 2, "coverage_blocks": k,
                     "drift_words": drift, "exact_value": str(envelope),
                     "value_float": float(envelope)})
    curves.append({"drift_words": drift, "steady_exact": str(plateau),
                   "first_bound_meeting_target": next((p["coverage_blocks"] for p in points if p["meets_target"]), None),
                   "points": points})

budgets = []
for delay in range(13):
    delta = cap(delay, 15)
    words = None if delta is None else Q * delta
    budgets.append({"delay": delay, "coverage_blocks": 15,
                    "state_transitions": 15 * (H + delay),
                    "drift_cap_words_exact": None if words is None else str(words),
                    "drift_cap_words_float": None if words is None else float(words)})
    rows.append({"series": "15_block_drift_cap", "delay": delay,
                 "coverage_blocks": 15, "drift_words": None,
                 "exact_value": None if words is None else str(words),
                 "value_float": None if words is None else float(words)})

data = {"schema": "hepta.derived-circuit-edit-budget.v1", "new_model_or_owner_runs": 0,
        "kind": "exact arithmetic evaluation of a conditional theorem, not measured performance",
        "derivation_v2_sha256": "2bccbe63f6074544fa3e260975389a75b895690a9c81dcd220595a9cdca7bee8",
        "independent_review_v2_sha256": "cf4de883c0deee064efea13bb76b1b66f2273e4937d9a8c45010c21a8fdd9814",
        "parameters": {"Q": Q, "kappa": str(KAPPA), "epsilon": str(EPSILON),
                       "E0": str(INITIAL), "target": str(TARGET), "H": H, "P": P},
        "formula": "R=epsilon/(1-kappa)+(B+P)*delta/(1-kappa)+B*delta/(1-kappa)^2; E_k<=R+kappa^k*max(E0-R,0); B=H+D",
        "assumptions": ["common contraction and invariant unit-cube state domain", "uniform physical error and full-map drift bounds", "fairness, state-age and parameter-age bounds under the reviewed block convention", "center initial history gives E0 at most 1/2"],
        "interpretation": ["A negative drift cap means this bound cannot certify the deadline, not physical impossibility", "Changing delay changes the number of state transitions in a coverage block", "No wall-time, learning utility, or foundation-model claim", "288/Q does not meet the separately registered owner edit budget 200/Q"],
        "curves": curves, "finite_budgets": budgets}
json_path = ROOT / (STEM + ".json")
json_path.write_text(json.dumps(data, indent=2) + "\n")
csv_path = ROOT / (STEM + ".csv")
with csv_path.open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.8))
fig.patch.set_facecolor("#f8fafc")
colors = ("#315a9b", "#237e79", "#bd7a1c", "#b64436")
for curve, color in zip(curves, colors):
    axes[0].plot([p["coverage_blocks"] for p in curve["points"]],
                 [p["bound_float"] for p in curve["points"]],
                 color=color, lw=2, label=f"drift = {curve['drift_words']}/Q")
axes[0].axhline(float(TARGET), color="#475569", ls="--", lw=1.3, label="target = 1/16")
axes[0].axvline(15, color="#94a3b8", ls=":", lw=1.2)
axes[0].set(yscale="log", xlabel="Coverage blocks (B = 4)", ylabel="Derived error upper bound",
            title="Editing consumes part of the tracking budget", xlim=(0, 24), ylim=(.002, .6))
axes[0].legend(frameon=False, fontsize=9, loc="upper right")
axes[1].plot([x["delay"] for x in budgets], [x["drift_cap_words_float"] for x in budgets],
             color="#315a9b", marker="o", lw=2)
axes[1].axhline(200, color="#bd7a1c", ls="--", lw=1.5, label="registered owner budget = 200/Q")
axes[1].scatter([2], [budgets[2]["drift_cap_words_float"]], color="#237e79", s=65, zorder=4)
axes[1].annotate("D = 2: 252.20/Q", xy=(2, budgets[2]["drift_cap_words_float"]),
                 xytext=(3.1, 310), arrowprops={"arrowstyle": "-", "color": "#64748b"}, fontsize=10)
axes[1].set(xlabel="Maximum state age D (H = 2, P = 1)", ylabel="Allowed drift multiplied by Q",
            title="A 15-block deadline limits edit size", xlim=(-.25, 12.3), ylim=(0, 530))
axes[1].legend(frameon=False, fontsize=9, loc="upper right")
for ax in axes:
    ax.set_facecolor("white")
    ax.grid(axis="y", alpha=.16)
    ax.set_axisbelow(True)
fig.suptitle("Neural Circuit: finite-time drift and delay budgets", x=.07, ha="left", y=.97,
             fontsize=15, weight="bold")
fig.text(.07, .075, "Conditional bounds evaluated with exact rational arithmetic; no model execution.\nA coverage block contains H + D state transitions; changing D changes block length. These are not measured wall times.",
         fontsize=9, color="#475569")
fig.subplots_adjust(left=.075, right=.98, bottom=.23, top=.82, wspace=.27)
outputs = [json_path, csv_path]
for extension in ("png", "svg"):
    path = ROOT / (STEM + "." + extension)
    fig.savefig(path, dpi=220, facecolor=fig.get_facecolor())
    outputs.append(path)
manifest = {"schema": "hepta.derived-circuit-figure.manifest.v1", "new_model_or_owner_runs": 0,
            "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "outputs": []}
for path in outputs:
    raw = path.read_bytes()
    manifest["outputs"].append({"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
(ROOT / (STEM + "_Manifest.json")).write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps({"manifest": manifest, "first_meeting_blocks": {str(c["drift_words"]): c["first_bound_meeting_target"] for c in curves}, "D2_cap_words": budgets[2]["drift_cap_words_exact"]}, indent=2))
