"""Plot the declared noisy-reset example; the plot is not a stability proof."""

from pathlib import Path
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    root = Path(__file__).resolve().parent
    out = root / "figures"
    out.mkdir(exist_ok=True)
    diffusion, cap, reset = 1.0, 1.0, 0.9
    delay, baseline, gain = 351 / 200, -5 / 2, 45 / 8
    boundaries = np.linspace(-1.65, 0.72, 600)
    gap = cap - reset
    rate = 1 / (delay + ((cap - boundaries) ** 2 - gap**2) / (2 * diffusion))
    omega = np.logspace(-3, 2.7, 2400)
    frequency = 1j * omega
    k = np.sqrt(frequency / diffusion)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, (left, right) = plt.subplots(1, 2, figsize=(11.6, 4.35))
    left.plot(boundaries, rate, color="#127C87", linewidth=2.5, label="Exact stationary firing rate")
    left.plot(boundaries, (boundaries - baseline) / gain, color="#646D7A", linestyle="--", label="Boundary-feedback equilibrium")
    for b, color, marker in [(-1.0, "#127C87", "o"), (0.0, "#D65446", "X"), (0.5, "#127C87", "o")]:
        j = 1 / (delay + ((cap - b) ** 2 - gap**2) / (2 * diffusion))
        left.scatter([b], [j], color=color, marker=marker, s=65, zorder=4)
        left.annotate(f"b = {b:g}", (b, j), xytext=(0, 12 if b != 0 else -22), textcoords="offset points", ha="center")
    left.set(xlabel="Boundary b", ylabel="Firing rate", title="A   Three exact steady states")
    left.text(0.03, 0.97, "Linear positive feedback; nonzero diffusion", transform=left.transAxes, va="top", fontsize=9, color="#475161")
    left.legend(loc="lower right", frameon=False, fontsize=8)
    sampled = []
    for b, style in [(-1.0, "-"), (0.5, "--")]:
        z = cap - b
        j = 1 / (delay + (z * z - gap * gap) / (2 * diffusion))
        hit = np.cosh(k * gap) / np.cosh(k * z)
        response = j * k * np.tanh(k * z) / (1 - np.exp(-frequency * delay) * hit)
        for tau, color in [(1.0, "#D65446"), (50.0, "#127C87")]:
            loop = np.abs(gain * response / (1 + tau * frequency))
            right.loglog(omega, loop, color=color, linestyle=style, linewidth=1.7,
                         label=f"b={b:g}, controller time={tau:g}")
            sampled.append({"boundary": b, "controller_time": tau, "sampled_maximum": float(loop.max())})
    right.axhline(1, color="#646D7A", linewidth=1, linestyle=":")
    right.text(0.02, 0.89, "Small-gain threshold = 1", transform=right.transAxes, color="#475161", fontsize=9)
    right.set(xlabel="Angular frequency", ylabel="Feedback-loop magnitude", title="B   Full renewal response includes delay")
    right.set_ylim(0.0001, 8)
    right.legend(loc="lower left", frameon=False, fontsize=8)
    for ax in (left, right):
        ax.grid(alpha=0.16)
    fig.suptitle("A continuous boundary can create bistability and delay-induced instability", fontsize=13, y=0.99)
    fig.text(0.5, 0.015, "Exact model formulas. Steady-state labels alone do not determine transient stability; see the separate spectrum certificates.", ha="center", fontsize=8, color="#475161")
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    for suffix in ("png", "svg"):
        fig.savefig(out / f"boundary_feedback.{suffix}", dpi=160, facecolor="white")
    plt.close(fig)
    (out / "FIGURE_DATA.json").write_text(json.dumps({
        "parameters": {"D": diffusion, "L": cap, "a": reset, "d": delay, "b0": baseline, "w": gain},
        "scope": "Visualization of the exact declared model. Sampled maxima are not rigorous bounds; use TRANSIENT_RESULTS.json for interval certificates.",
        "sampled_curves": sampled,
    }, indent=2) + "\n")
    print(out / "boundary_feedback.png")


if __name__ == "__main__":
    main()
