"""Plot the published native feedback traces; never execute the experiment."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np


def states(case, q):
    initial = [float(Fraction(x)) for x in case["initial"]]
    native = np.array([initial] + [[x / q for x in r["output_q24"]] for r in case["trace"]])
    ideal = np.array([initial] + [[float(Fraction(x)) for x in r["ideal"]] for r in case["trace"]])
    return np.array([0] + [r["step"] for r in case["trace"]]), native, ideal


def main(source, destination):
    raw = source.read_bytes()
    data = json.loads(raw)
    assert data["experiment"] == "fixed_synthetic_coupled_feedback_v1"
    assert len(data["cases"]) == 2 and data["native_calls"] == 64
    assert not data["real_data_used"] and not data["production_cell_owners_used"]
    a, b = data["cases"]
    q = data["q"]
    ta, an, ai = states(a, q)
    tb, bn, bi = states(b, q)
    amp_n = np.max(np.abs(an), axis=1) / float(Fraction(a["initial_infinity_norm"]))
    amp_i = np.max(np.abs(ai), axis=1) / float(Fraction(a["initial_infinity_norm"]))
    weights = np.array([float(Fraction(x)) for x in b["contraction_weights"]])
    norm_n, norm_i = [np.max(np.abs(x) / weights, axis=1) for x in (bn, bi)]
    zero_step = int(tb[np.flatnonzero(norm_n == 0)[0]])
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))
    fig.subplots_adjust(left=.085, right=.98, bottom=.21, top=.80, wspace=.31)
    ideal_color, native_color = "#234766", "#c85b24"
    for ax, t, ideal, native in zip(axes, (ta, tb), (amp_i, norm_i), (amp_n, norm_n)):
        ax.plot(t, ideal, color=ideal_color, lw=1.8, label="Ideal real-valued trace")
        ax.plot(t, native, color=native_color, marker="o", linestyle="none", markevery=2,
                markersize=4.8, markerfacecolor="white", markeredgewidth=1.3, label="Native Q24 trace")
        ax.set(xlim=(-.5, 33), xticks=(0, 8, 16, 24, 32), xlabel="Synchronous feedback step")
        ax.grid(axis="y", which="major", color="#dce2e7", lw=.7)
        ax.set_axisbelow(True)
    axes[0].set(title="A  Coupled amplification", yscale="log", ylim=(.75, 2200),
                ylabel=r"Amplification  $\|x_t\|_\infty / \|x_0\|_\infty$")
    axes[0].yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:,.0f}"))
    axes[0].text(.04, .94, "Self gain: 0.5\nSpectral radius: 1.25", transform=axes[0].transAxes, va="top")
    axes[0].annotate(f"At step 32\nNative: {amp_n[-1]:,.2f}×\nIdeal: {amp_i[-1]:,.2f}×",
                     xy=(32, amp_n[-1]), xytext=(.47, .69), textcoords="axes fraction",
                     fontsize=9.5, arrowprops={"arrowstyle": "->", "color": native_color, "lw": 1})
    axes[0].legend(loc="lower right", frameon=False, fontsize=9)
    axes[1].set_yscale("symlog", linthresh=1 / q, linscale=1)
    axes[1].set(title="B  Weighted contraction", ylim=(-.18 / q, .11),
                ylabel=r"Weighted norm  $\|x_t\|_{\infty,w}$  (symlog)")
    axes[1].set_yticks([0, 1 / q, 1e-6, 1e-4, 1e-2],
                       labels=["0", r"$Q^{-1}$", r"$10^{-6}$", r"$10^{-4}$", r"$10^{-2}$"])
    axes[1].axhspan(0, 1 / q, color="#778899", alpha=.08, zorder=0)
    axes[1].axhline(0, color="#778899", lw=.6, zorder=0)
    axes[1].text(.49, .62, r"$w=(4,1)$" + "\nWeighted gain: 0.5", transform=axes[1].transAxes)
    axes[1].annotate(f"Native reaches exact zero\nat step {zero_step}", xy=(zero_step, 0),
                     xytext=(.56, .34), textcoords="axes fraction", fontsize=9.5,
                     arrowprops={"arrowstyle": "->", "color": native_color, "lw": 1})
    axes[1].legend(loc="upper right", frameon=False, fontsize=9)
    fig.suptitle("Coupling changes feedback stability", fontsize=16, fontweight="bold", y=.965)
    fig.text(.5, .89, "Two fixed synthetic systems  ·  Q = 2²⁴  ·  32 steps per system", ha="center", color="#44515b")
    fig.text(.5, .105, "Panel B is linear below Q⁻¹; zero values are retained exactly, without an epsilon offset.",
             ha="center", fontsize=9, color="#44515b")
    fig.text(.5, .055, "Published traces only  ·  64 native calls / 128 scalar outputs  ·  Not a production seven-cell evaluation",
             ha="center", fontsize=9, color="#44515b")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destination, dpi=220, facecolor="white", metadata={"SourceSHA256": sha256(raw).hexdigest()})
    plt.close(fig)
    print(json.dumps({"source_sha256": sha256(raw).hexdigest(), "output_sha256": sha256(destination.read_bytes()).hexdigest(),
                      "bytes": destination.stat().st_size, "pixels": [2640, 1210], "native_zero_step": zero_step}))


if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=base / "results/feedback_stability.json")
    parser.add_argument("--output", type=Path, default=base / "results/coupled_stability.png")
    args = parser.parse_args()
    main(args.input, args.output)
