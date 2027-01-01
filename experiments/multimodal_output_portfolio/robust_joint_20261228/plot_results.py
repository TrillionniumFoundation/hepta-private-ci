"""Plot unchanged collected Colab synthetic rare-event results."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
result = json.loads((root / "mixture_results_colab.json").read_text())
plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 3, figsize=(12.4, 4.2), sharex=True)
styles = [("empirical", "Empirical law", "#9b5a1a", "o"),
          ("tv", "Anytime TV", "#8b8d93", "s"),
          ("mixture", "Binary mixture", "#126e91", "D")]
for ax, probability in zip(axes, [0., .0001, .0005]):
    rows = sorted([r for r in result["comparisons"] if r["p_bad"] == probability],
                  key=lambda row: row["n"])
    for key, label, color, marker in styles:
        ax.plot([r["n"] for r in rows],
                [r[key]["empirical_training_mixture_root_ce"] for r in rows],
                color=color, marker=marker, linewidth=1.8, markersize=4,
                label=label, linestyle="--" if key == "tv" else "-")
    ax.axhline(max(.4, rows[0]["true_continue_ce"]), color="#193b29",
               linewidth=1.1, linestyle=":", label="Known-law optimum")
    ax.set_xscale("log", base=2)
    ax.set_title(f"Bad-outcome probability = {probability:g}")
    ax.set_xlabel("Training observations (log scale)")
    ax.grid(alpha=.16)
    ax.set_xticks([256, 16384, 1048576], ["256", "16,384", "1,048,576"])
axes[0].set_ylabel("Root certainty equivalent (higher is better)")
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False,
           bbox_to_anchor=(.5, .96))
fig.suptitle("Tail-risk control: information cost and conservatism", y=1.03, fontsize=14)
fig.text(.5, -.01, "Synthetic two-outcome law; 512 training repetitions per point. "
         "Counts sampled directly; no natural generation measured.",
         ha="center", fontsize=9, color="#444444")
fig.tight_layout(rect=(0, .03, 1, .87))
for suffix in ["png", "svg"]:
    fig.savefig(root / f"rare_event_root_ce.{suffix}", dpi=180, bbox_inches="tight")
plt.close(fig)
