"""Render saved arithmetic results; does not run experiments or resample data."""
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "delivery"
OUT.mkdir(exist_ok=True)
audit = json.loads((ROOT / "record_audit_result/RESULT.json").read_text())
boot = json.loads((ROOT / "paired_bootstrap_once/RESULT.json").read_text())
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
    "axes.spines.right": False, "svg.fonttype": "none", "savefig.facecolor": "white"})
fig, (ax, bx) = plt.subplots(1, 2, figsize=(14.6, 7.0), gridspec_kw={"width_ratios": [1.14, 1]})
colors = {"base": "#667085", "training": "#1570A6", "analytic": "#6941C6", "agent": "#C65A11"}
labels = [("Base", (6, -7)), ("LoRA", (-32, 6)), ("EWC", (5, -2)), ("O-LoRA", (7, 6)),
    ("InfLoRA", (6, 5)), ("KL", (6, -4)), ("Replay", (-38, -8)), ("KL + replay", (-48, 19)),
    ("Null-space", (-46, -27)), ("RegMean", (-62, -14)), ("ALTER-N", (-59, 15)),
    ("ALTER-R", (-64, -14)), ("Agent best", (5, -8)), ("Agent mean (4)", (-64, 7))]
for i, (row, (label, offset)) in enumerate(zip(audit["rows"], labels)):
    group = "base" if i == 0 else "training" if i <= 7 else "analytic" if i <= 11 else "agent"
    x, y = row["success"]["old"], row["success"]["new"]
    ax.scatter(x, y, s=62 if group != "agent" else 88, c=colors[group], edgecolor="white", linewidth=.8,
        marker="D" if group == "agent" else "o", zorder=4)
    ax.annotate(label, (x, y), xytext=offset, textcoords="offset points", fontsize=9,
        color=colors[group], arrowprops={"arrowstyle": "-", "color": colors[group], "lw": .5})
ax.set(xlim=(15, 107), ylim=(10, 87), xlabel="Old-task success, equal-weight mean (%)",
    ylabel="New-task success (%)", title="A  Released Table II checkpoint outcomes")
ax.grid(alpha=.18, zorder=0)
ax.legend(handles=[Line2D([0], [0], color=colors[k], marker="o", linestyle="", label=v)
    for k, v in [("base", "Base"), ("training", "Training methods"), ("analytic", "Analytic edits"),
                 ("agent", "Agent programs")]], loc="lower left", fontsize=8, ncol=2, frameon=False)
chosen = ["ALTER-N (AlphaEdit)", "ALTER-R(0.3)", "Best session (s=0.5)", "Mean of the four sessions"]
short = ["ALTER-N\n2 checkpoints", "ALTER-R(0.3)\n2 checkpoints", "Agent best\n1 checkpoint", "Agent mean\n4 fixed programs"]
rows = {r["row"]: r for r in boot["metrics"]["success"]}
for y, name in enumerate(chosen):
    for tier, dy, color, marker in [("new", -.12, "#1570A6", "o"), ("old", .12, "#6941C6", "s")]:
        e = rows[name]["paired_differences"][tier]
        x, low, high = 100*e["est"], 100*e["ci95"][0], 100*e["ci95"][1]
        bx.errorbar(x, y+dy, xerr=[[x-low], [high-x]], fmt=marker, ms=6, color=color, capsize=3, lw=1.4)
        bx.annotate(f"{x:+.2f}", (x, y+dy), xytext=(0, -14 if tier == "new" else 9),
            textcoords="offset points", ha="center", fontsize=9, color=color)
bx.axvline(0, color="#98A2B3", lw=1, linestyle="--")
bx.set(yticks=range(4), yticklabels=short, ylim=(3.65, -.6), xlim=(-32, 77),
    xlabel="Paired change from corresponding LoRA parent (percentage points)",
    title="B  Conditional 95% cluster-bootstrap intervals")
bx.grid(axis="x", alpha=.18)
bx.legend(handles=[Line2D([0], [0], color="#1570A6", marker="o", label="New task"),
    Line2D([0], [0], color="#6941C6", marker="s", label="Old-task mean")],
    loc="lower right", frameon=False, fontsize=9)
fig.suptitle("ALTER: analytic repair retains learning; Agent outcomes vary across programs", fontsize=15, fontweight="bold", y=.97)
fig.text(.055, .055,
    "25 immutable arms × 600 episodes; 15,000 records verified. Old = mean(a, b1, b2, c); tier d is separate.\n"
    "Intervals: 10,000 paired layout/state-cluster draws, fixed released checkpoints. They exclude training-seed / Agent-session uncertainty.\n"
    "Source: lzrbit/ALTER@770e4828; HF dataset@34349f60. This work verifies records and operators; no new robot evaluation.",
    fontsize=8.8, color="#475467", va="bottom", linespacing=1.5)
fig.subplots_adjust(left=.065, right=.98, top=.86, bottom=.24, wspace=.34)
stem = OUT / "Hepta_ALTER_Released_Checkpoint_Comparison_20261221_0b80"
for ext in ("png", "svg", "pdf"):
    fig.savefig(stem.with_suffix("."+ext), dpi=200, bbox_inches="tight")
print("Rendered saved record and bootstrap results to PNG, SVG and PDF.")
