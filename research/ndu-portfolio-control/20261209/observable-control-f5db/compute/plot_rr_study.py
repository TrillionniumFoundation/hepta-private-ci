"""Plot every frozen endpoint from the independently recomputed original table."""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


ROOT = Path(__file__).resolve().parent / "rr-v2" / "independent-statistical-readback"
with (ROOT / "ALL_NINE_ENDPOINTS.csv").open() as handle:
    rows = list(csv.DictReader(handle))
if len(rows) != 9 or sum(row["FIT_selected"] == "True" for row in rows) != 1:
    raise ValueError("Plot requires the entire frozen population and original FIT proposal")

styles = {
    "raw_ndu": ("#66788a", "Raw NDU"),
    "cv_ndu": ("#ad5c16", "NDU + variance reduction"),
    "cv_fixed_risk": ("#087f8c", "NDU + fixed risk weight"),
    "cv_dual_risk": ("#7a50a1", "NDU + dual risk weight"),
}
fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.4), sharex=True, sharey=True)
for axis, metric, title in zip(
        axes, ("joint", "joint_sampled_text"),
        ("Joint-risk surrogate: text Rao–Blackwellization", "Joint risk: actual sampled student text"), strict=True):
    axis.set_title(title, fontsize=11, pad=15)
    axis.axhline(.65, color="#9e3541", linestyle="--", linewidth=1.2)
    axis.text(.657, .6512, "Target risk cap 0.65", color="#9e3541", fontsize=9)
    for row in rows:
        name, x, y = row["endpoint"], float(row["ndu_J"]), float(row[metric])
        if name == "ancestor":
            axis.scatter(x, y, s=125, color="#18212b", marker="*", zorder=5)
        else:
            arm, seed = name.split("-seed")
            color, _ = styles[arm]
            axis.scatter(x, y, s=55, color=color, marker="o" if seed.endswith("1801") else "s", zorder=5)
        if row["FIT_selected"] == "True":
            axis.scatter(x, y, s=220, facecolors="none", edgecolors="#18212b", linewidths=1.3, zorder=6)
            axis.annotate("Frozen FIT proposal", (x, y), xytext=(.6567, y - .007),
                          fontsize=9, color="#18212b",
                          arrowprops={"arrowstyle": "-", "color": "#18212b", "linewidth": .8})
    axis.set_xlim(.6565, .6733)
    axis.set_ylim(.615, .735)
    axis.set_xticks((.66, .665, .67))
    axis.grid(alpha=.18)
    axis.set_xlabel("Capped recursive inverse objective J  (lower is better)", fontsize=10, labelpad=10)
    axis.spines[["top", "right"]].set_visible(False)
axes[0].set_ylabel("Reported joint-risk mean  (lower is better)", fontsize=10)
legend = [Line2D([], [], color="#18212b", marker="*", linestyle="none", markersize=10, label="Ancestor")]
legend += [Line2D([], [], color=color, marker="o", linestyle="none", markersize=6, label=label)
           for color, label in styles.values()]
fig.legend(handles=legend, loc="lower center", bbox_to_anchor=(.5, .076), ncol=3, frameon=False, fontsize=9)
fig.suptitle("Registered RR–NDU study: all 9 frozen endpoints", fontsize=15, y=.98)
fig.text(.5, .019,
         "120 updates per trained endpoint. Points: 120 confirmation inputs each; circles/squares: two seeds.\n"
         "The cap line is a target, not an acceptance result. Nominal paired intervals are reported separately.",
         ha="center", fontsize=8.5, color="#45515e")
fig.subplots_adjust(left=.08, right=.98, top=.86, bottom=.26, wspace=.12)
for extension in ("png", "svg"):
    target = ROOT / ("ALL_ENDPOINTS_RISK_AND_NDU." + extension)
    if target.exists():
        raise FileExistsError(target)
    fig.savefig(target, dpi=180, facecolor="white", metadata={"Creator": "Hepta retained-statistics review"})
    if extension == "svg":
        target.write_text("\n".join(line.rstrip() for line in target.read_text().splitlines()) + "\n")
plt.close(fig)
print("Saved complete endpoint comparison as PNG and SVG")
