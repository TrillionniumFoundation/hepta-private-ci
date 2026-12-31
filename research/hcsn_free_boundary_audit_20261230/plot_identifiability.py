"""Plot recorded observation spectra; no model fitting or invented data."""

import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "tools/hcsn/feature_gauge_20261230/results.json"
EXPECTED_SHA256 = "9ce1de318b6887169daaa18eb4bfbe35133c4de651db9c4218170a6c8b336434"


def main():
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED_SHA256:
        raise ValueError("The plotted qualification file differs from the declared source")
    record = json.loads(raw)
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "savefig.facecolor": "white"})
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.4), sharey=True)
    colors = {"raw_nine": "#7c8992", "time_only_eight": "#c96d2d", "feature_seven": "#137c70"}
    labels = {"raw_nine": "Original 9 parameters", "time_only_eight": "Fixed time: 8 coordinates",
              "feature_seven": "Fixed time and coupon: 7 coordinates"}
    panels = [("narrow", "A  Narrow observation interval", "20 fixed assets; log-distance 0.22 to 0.38"),
              ("wide", "B  Wider observation interval", "24 fixed assets; log-distance 0.03 to 1.20")]
    for ax, (key, title, subtitle) in zip(axes, panels):
        panel = record["observation_spectra"][key]
        for name, values in panel.items():
            values = np.asarray(values["singular_values"])
            ax.semilogy(np.arange(1, len(values) + 1), values, marker="o", linewidth=2,
                        markersize=5, color=colors[name], label=labels[name])
        ax.axhspan(1e-17, 1e-13, color="#e9edf0", alpha=.8)
        ax.text(1.2, 2.5e-15, "Roundoff-scale numerical zeros", color="#596169", fontsize=10)
        ax.set_title(title + "\n" + subtitle, loc="left", pad=13)
        ax.set_xlabel("Ordered singular value")
        ax.set_xticks(range(1, 10))
        ax.set_ylim(1e-17, 2.)
        ax.grid(axis="y", alpha=.14)
        cond = panel["feature_seven"]["largest_over_smallest"]
        ax.text(.04, .49, f"7-coordinate condition number: {cond:,.0f}", transform=ax.transAxes,
                fontsize=11, color=colors["feature_seven"], fontweight="bold")
    axes[0].set_ylabel("Singular value of the scaled Call / G / F observation Jacobian")
    axes[1].legend(loc="upper right", frameon=False, fontsize=9)
    fig.suptitle("HCSN parameter fields: two exact equivalences and remaining conditioning", fontsize=16)
    fig.text(.06, .02, "Same fixed-asset observations and declared parameter scales. Numerical rank is 7 in both panels; global identifiability is not inferred.", fontsize=10)
    fig.tight_layout(rect=(0, .06, 1, .91))
    for extension in ("png", "pdf"):
        fig.savefig(HERE / f"HCSN_Identifiability.{extension}", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
