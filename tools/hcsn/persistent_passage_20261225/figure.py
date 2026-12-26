"""Export the declared-model diagnostics as reproducible scientific figures."""
import hashlib
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from persistent import Grid
from check import one_window


def run():
    root = Path(__file__).resolve().parent
    results = json.loads((root/"RESULTS_LOCAL.json").read_text())
    summary = json.loads((root/"SUMMARY_LOCAL.json").read_text())
    if not results["complete"]:
        raise ValueError("complete training panel required")
    partitions = [1, 2, 4, 8, 16]
    grid = Grid(.05, 60, .5, .5, .8)
    curves = {mode: [float(one_window(grid, 0, 1, windows=n, memory=mode).evidence([0])[0])
                     for n in partitions] for mode in ("persistent", "restart")}
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none", "figure.facecolor": "white"})
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.6), constrained_layout=True)
    ax = axes[0, 0]
    for mode, color in [("persistent", "#1565a8"), ("restart", "#cf5b2e")]:
        ax.plot(partitions, curves[mode], "o-", color=color, label=mode)
    ax.set(xscale="log", xlabel="Windows covering the same total time", ylabel="P(at least one hit)",
           title="A  Window splitting exposes the restart approximation")
    ax.set_xticks(partitions, labels=partitions)
    ax.legend(frameon=False)
    ax.grid(alpha=.2)
    styles = [("persistent_analytic", "Persistent + moving boundary", "#1565a8"),
              ("fixed_boundary_analytic", "Persistent + fixed boundary", "#558b2f"),
              ("restart_analytic", "Restart each window", "#cf5b2e"),
              ("persistent_marked_em", "Persistent + marked-event EM", "#8e5195")]
    ax = axes[0, 1]
    for method, label, color in styles:
        means, errors = [], []
        for n in [128, 512]:
            scores = [r["test_nll"] for r in results["runs"] if r["method"] == method and r["train_count"] == n]
            means.append(np.mean(scores)); errors.append(np.std(scores, ddof=1))
        ax.errorbar([128, 512], means, yerr=errors, marker="o", capsize=3, label=label, color=color)
    ax.set(xlabel="Training examples", ylabel="Held-out NLL (lower is better)",
           title="B  Four seeds; bars show seed standard deviations")
    ax.set_xticks([128, 512])
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.grid(alpha=.2)
    ax = axes[1, 0]
    pairs = summary["paired_results"]
    values = [r["ad_over_analytic_wall"] for r in pairs]
    ax.scatter(range(1, len(values)+1), values, s=45, color="#1565a8")
    ax.axhline(1, color="#555555", linewidth=1, linestyle="--", label="equal wall time")
    ax.axhline(np.median(values), color="#8e5195", linewidth=1.5, label=f"paired median = {np.median(values):.2f}")
    ax.set(xlabel="Matched seed / sample-size pair", ylabel="Torch AD time / analytic time",
           title="C  Identical loss, initialization and optimizer")
    ax.legend(frameon=False, fontsize=9)
    ax.grid(alpha=.2)
    ax = axes[1, 1]
    lookup = {(r["seed"], r["train_count"], r["method"]): r for r in results["runs"]}
    for seed in [7361, 7362, 7363, 7364]:
        record = lookup[(seed, 512, "persistent_marked_em")]
        optimum = lookup[(seed, 512, "persistent_analytic")]["training_objective"]
        history = record["history"]
        gaps = [h["loss"]-optimum for h in history]
        ax.plot([h["full_passes"] for h in history], gaps, label=str(seed))
    ax.set(xlabel="Accounted full sequence passes", ylabel="Loss above the direct analytic fit",
           title="D  EM is monotone but exhausts the declared budget")
    ax.legend(frameon=False, fontsize=8, ncol=2)
    ax.grid(alpha=.2)
    fig.suptitle("Persistent first-passage neurons: finite-grid synthetic qualification", fontsize=14)
    fig.savefig(root/"PERSISTENT_DIAGNOSTICS.png", dpi=180)
    fig.savefig(root/"PERSISTENT_DIAGNOSTICS.svg")
    plt.close(fig)
    (root/"PLOT_DATA.json").write_text(json.dumps({"partitions": partitions, "curves": curves,
        "source_sha256": {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                           for name in ("RESULTS_LOCAL.json", "SUMMARY_LOCAL.json", "figure.py")}}, indent=2)+"\n")


if __name__ == "__main__":
    run()
