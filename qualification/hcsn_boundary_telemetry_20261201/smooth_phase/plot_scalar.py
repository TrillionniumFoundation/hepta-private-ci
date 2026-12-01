"""Scientific figure from the archived scalar checks, without synthetic data."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from scalar import I_CRIT, omega


def main():
    directory = Path(__file__).resolve().parent
    data = json.loads((directory / "scalar_results.json").read_text())
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 2, figsize=(11.8, 7.5), constrained_layout=True)
    phase = np.linspace(-np.pi, np.pi, 501)
    for epsilon, label, color in [(-0.05, "Rest: I = Ic - 0.05", "#3c64a4"),
                                   (0, "Critical: I = Ic", "#707070"),
                                   (0.05, "Rotation: I = Ic + 0.05", "#c15c29")]:
        axes[0, 0].plot(phase, omega(phase, I_CRIT + epsilon), label=label, color=color)
    axes[0, 0].axhline(0, color="black", lw=0.6)
    axes[0, 0].set(xlabel="Phase (radians)", ylabel="Phase velocity", title="A. Added circle topology permits smooth recovery")
    axes[0, 0].legend(frameon=False, fontsize=9)

    rows = data["scalar"]["snic_asymptotic"]
    epsilon = [row["epsilon"] for row in rows]
    axes[0, 1].semilogx(epsilon, [row["sqrt_epsilon_times_period"] for row in rows], "o-", color="#3c64a4", label="Numerical period integral")
    axes[0, 1].axhline(rows[0]["limit"], ls="--", color="#c15c29", label="Derived asymptotic limit")
    axes[0, 1].set(xlabel="Excess drive: I - Ic", ylabel="sqrt(I - Ic) × period", title="B. Classical SNIC law, with price-dependent coefficient")
    axes[0, 1].legend(frameon=False, fontsize=9)

    crossing = data["coupled_gradient"]
    sample = [(0, crossing["readout"], np.nan)]
    for row in crossing["checks"]:
        sample.extend([(-row["step"], row["readout_left"], row["count_left"][0]),
                       (row["step"], row["readout_right"], row["count_right"][0])])
    sample = np.asarray(sorted(sample))
    axes[1, 0].plot(sample[:, 0] * 1e4, (sample[:, 1] - crossing["readout"]) * 1e4, "o-", color="#3c64a4", label="Continuous readout")
    axes[1, 0].axvline(0, ls=":", color="#888888")
    axes[1, 0].set(xlabel="Coupling offset from count change (× 1e-4)", ylabel="Readout difference (× 1e-4)", title="C. Output stays continuous when the count changes")
    count_axis = axes[1, 0].twinx()
    count_axis.scatter(sample[:, 0] * 1e4, sample[:, 2], marker="^", facecolors="none", edgecolors="#c15c29", label="Integer count")
    count_axis.set(ylabel="Diagnostic spike count", yticks=[3, 4], ylim=(2.75, 4.25))
    axes[1, 0].legend(loc="upper center", frameon=False, fontsize=9)
    count_axis.legend(loc="lower center", frameon=False, fontsize=9)

    rows = crossing["checks"]
    step = np.array([row["step"] for row in rows])
    axes[1, 1].loglog(step, [row["tangent_error"] for row in rows], "o-", color="#3c64a4", label="Tangent vs independent forward FD")
    axes[1, 1].loglog(step, [row["one_sided_tangent_difference"] for row in rows], "s-", color="#c15c29", label="Difference of left / right tangents")
    axes[1, 1].set(xlabel="Coupling perturbation", ylabel="Absolute error / difference", title="D. Ordinary tangent gradients cross the diagnostic event")
    axes[1, 1].legend(frameon=False, fontsize=9)
    fig.suptitle("Fixed He-Xiong prices in a theta/QIF phase model", fontsize=14)
    for ax in axes.flat:
        ax.grid(alpha=0.16)
    fig.savefig(directory / "scalar_figure.png", dpi=180)
    fig.savefig(directory / "scalar_figure.svg")
    plt.close(fig)


if __name__ == "__main__":
    main()
