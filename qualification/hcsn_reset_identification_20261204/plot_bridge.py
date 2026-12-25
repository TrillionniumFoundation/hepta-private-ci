"""Plot frozen synthetic results without refitting or selecting a seed."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    root = Path(__file__).resolve().parent
    source = root / "hx_reset_bridge"
    data = json.loads((source / "results.json").read_text())
    kernels = np.load(source / "kernels.npz")
    truth = np.array(data["neural_extension"]["truth"])
    oracle = np.array(data["oracle_rate_matched_control"]["weights"])
    fit = np.array([row["weights"] for row in data["fits"]])
    reference = kernels["reference_categories"]
    primary = kernels["fit_categories"]
    true_prob, oracle_prob = reference @ truth, reference @ oracle
    predictions = primary @ fit.T
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), gridspec_kw={"width_ratios": [1.6, 1]})
    edges = np.linspace(.05, 8.05, 81)
    ax = axes[0]
    ax.stairs(true_prob[:-1] / .1, edges, color="#16324F", linewidth=2, label="True reset law (520 cells)")
    ax.stairs(oracle_prob[:-1] / .1, edges, color="#C76A28", linewidth=1.7, label="Same mean rate, wrong reset")
    for i in range(3):
        ax.stairs(predictions[:-1, i] / .1, edges, color="#0E8A78", linewidth=1,
                  alpha=.75, label="Learned reset (260 cells), 3 seeds" if i == 0 else None)
    ax.set(xlabel="Time to event, including 0.05 refractory interval",
           ylabel="Event probability / bin width", xlim=(0, 8.05),
           title="A. Equal mean rate can hide timing errors")
    ax.legend(frameon=False, fontsize=8.4)
    ax.text(.98, .67, "Rate-matched control TV: 0.2208\nLearned reset TV: 0.0015–0.0034",
            transform=ax.transAxes, ha="right", va="top", fontsize=9)
    ax = axes[1]
    values = [data["oracle_rate_matched_control"]["renewal"]["limiting_count_fano"]]
    values += [x["renewal"]["limiting_count_fano"] for x in data["fits"]]
    labels = ["Rate-matched\ncontrol"] + [f"Learned\n{x['seed']}" for x in data["fits"]]
    ax.scatter(range(4), values, c=["#C76A28"] + ["#0E8A78"] * 3, s=55, zorder=3)
    expected = data["truth_renewal"]["limiting_count_fano"]
    ax.axhline(expected, color="#16324F", linewidth=1.5, label=f"Truth: {expected:.4f}")
    ax.set(xticks=range(4), xticklabels=labels, ylabel="Long-time count Fano factor",
           ylim=(.57, .84), title="B. Reset learning restores dispersion")
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    ax.grid(axis="y", alpha=.2)
    fig.suptitle("Original He–Xiong price feedback with a learned regenerative reset law", fontsize=13)
    censor = (true_prob[-1], oracle_prob[-1], predictions[-1].min(), predictions[-1].max())
    fig.text(.5, .015,
             "Synthetic fixed-parameter study; 8,192 train / 32,768 held intervals per seed. "
             "No speed or real-neuron claim.\n"
             f"Censored mass after 8 active units: truth {censor[0]:.3f}, control {censor[1]:.3f}, "
             f"learned {censor[2]:.3f}–{censor[3]:.3f}. Three seeds are individual fits, not confidence intervals.",
             ha="center", va="bottom", fontsize=8)
    fig.tight_layout(rect=(0, .10, 1, .94))
    out = root / "reports" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "original_price_reset.png", dpi=180)
    fig.savefig(out / "original_price_reset.svg")
    svg = out / "original_price_reset.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")


if __name__ == "__main__":
    main()
