#!/usr/bin/env python3
"""Render analytical bounds and the existing exact result; no experiment rerun."""
from fractions import Fraction
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    here = Path(__file__).resolve().parent
    result = json.loads((here / "run_v1/RESULT.json").read_text())
    record = result["enumeration"]["rare_radius_tail_upper_via_stricter_r"]
    tail = float(Fraction(int(record["numerator"]), int(record["denominator"])))
    n = np.geomspace(16, 4096, 400)
    logarithm = math.log(1600)
    delta, beta, mesh = 1 / 20, 1 / 10, 1 / 64
    base_coefficient = 2 + 3 * beta + 5 * beta / (16 * mesh)
    ordinary = np.minimum(1, np.sqrt(logarithm / (2 * n)))
    rare = np.minimum(1, np.sqrt(2 * mesh * logarithm / n) + logarithm / (3 * n))
    refined_coefficient = 2 + 3 * beta + (5 * beta / (16 * mesh)) * np.minimum(
        1, 4 * mesh + 6 * rare
    )
    curves = [
        (np.minimum(2 * delta, delta * base_coefficient * ordinary), "Same-sample Hoeffding", "#7f8794"),
        (np.minimum(2 * delta, delta * base_coefficient * rare), "Rare-transition bound", "#2d71b8"),
        (np.minimum(2 * delta, delta * refined_coefficient * rare), "Rare variance refinement", "#008975"),
    ]
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelcolor": "#25344a",
                         "text.color": "#25344a", "xtick.color": "#435269", "ytick.color": "#435269"}):
        figure, axes = plt.subplots(1, 2, figsize=(11.8, 5.2), gridspec_kw={"width_ratios": [1.65, 1]})
        for values, label, color in curves:
            axes[0].plot(n, values, color=color, lw=2.2, label=label)
        axes[0].axvline(128, color="#8a93a0", ls=":", lw=1.2)
        axes[0].axhline(1 / 200, color="#ba6b31", ls="--", lw=1.5, label="Enumerated threshold r = 1/200")
        axes[0].set(xscale="log", yscale="log", xlabel="Samples per action row, n",
                    ylabel="Simultaneous increment-error radius", title="A  Analytical bounds, fixed mesh")
        axes[0].set_xticks([16, 32, 64, 128, 256, 512, 1024, 4096],
                          ["16", "32", "64", "128", "256", "512", "1024", "4096"])
        axes[0].grid(axis="both", alpha=0.16)
        axes[0].legend(loc="lower left", frameon=False, fontsize=8.6)
        bars = axes[1].bar([0, 1], [0.01, tail], width=0.55, color=["#7f8794", "#008975"])
        axes[1].set(yscale="log", ylim=(1e-5, 0.08), ylabel="Probability upper bound",
                    title="B  Exact finite result, n = 128")
        axes[1].set_xticks([0, 1], ["Requested\nbudget", "Two-row\nunion upper"])
        axes[1].grid(axis="y", alpha=0.16)
        for bar, text in zip(bars, ["0.01", "0.0001308767"]):
            axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 1.3,
                         text, ha="center", va="bottom", fontsize=10)
        figure.suptitle("Paired risk estimates under rare transitions", x=0.06, ha="left",
                        fontsize=16, fontweight="bold")
        figure.text(0.06, 0.89, "h = kappa = 1/64  |  Two original physical laws  |  Complete terminal values",
                    color="#59687a", fontsize=10)
        figure.text(0.06, 0.04, "Curves use floating point for display only. The finite result uses exact integer / rational arithmetic.\n"
                    "366,145 count vectors; 732,290 classifications; no unresolved mass. No sampling or training.",
                    color="#59687a", fontsize=9)
        figure.subplots_adjust(left=0.085, right=0.97, top=0.79, bottom=0.2, wspace=0.4)
        figure.savefig(here / "RADIUS_COMPARISON.svg")
        figure.savefig(here / "RADIUS_COMPARISON.png", dpi=180)
        plt.close(figure)
    print(json.dumps({"rendered": ["RADIUS_COMPARISON.svg", "RADIUS_COMPARISON.png"],
                      "additional_enumeration_runs": 0, "floating_point_for_display_only": True}))


if __name__ == "__main__":
    main()
