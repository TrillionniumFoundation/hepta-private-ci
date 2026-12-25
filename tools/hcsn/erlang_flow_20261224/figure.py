"""Scientific panels from the closed form and the measured periodic orbits."""

import json
from pathlib import Path
import sys
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np
import torch
from cell import channels


def render():
    plt.rcParams.update(
        {
            "svg.fonttype": "none",
            "svg.hashsalt": "hcsn-24",
            "font.family": "DejaVu Sans",
            "font.size": 10,
        }
    )
    paper = "#fcfbf6"
    ink = "#142e43"
    teal = "#007f75"
    blue = "#3e64b7"
    orange = "#cb5028"
    gray = "#5c7080"
    fig, axs = plt.subplots(2, 2, figsize=(12.4, 8.1), facecolor=paper)
    fig.subplots_adjust(
        left=0.08, right=0.965, bottom=0.118, top=0.805, wspace=0.26, hspace=0.65
    )
    fig.text(
        0.055,
        0.926,
        "From boundary prices to a continuous pulse",
        fontsize=23,
        weight="bold",
        color=ink,
    )
    fig.text(
        0.055,
        0.876,
        "Two-stage debt kernel    /    Continuous-time oscillator with a delayed restoring signal",
        color=gray,
        fontsize=11.5,
    )
    for ax in axs.flat:
        ax.set_facecolor(paper)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#aeb9bb")
        ax.grid(axis="y", color="#d6dcdb", lw=0.65)
        ax.tick_params(colors=gray, length=0, pad=6)
        ax.set_axisbelow(True)

    def label(ax, title, xlabel):
        ax.set_title(title, fontsize=13.2, loc="left", weight="bold", color=ink, pad=10)
        ax.set_xlabel(xlabel, color=gray, labelpad=7)

    def key(ax, loc):
        ax.legend(
            loc=loc,
            facecolor=paper,
            edgecolor="none",
            framealpha=0.86,
            fontsize=9,
            ncol=1,
        )

    a = axs[0, 0]
    x = torch.linspace(-0.6, 2.4, 301, dtype=torch.double)
    c, p, f = channels(x)
    a.axvspan(-0.6, 0, facecolor="#efe2d8", alpha=0.56)
    a.axvline(0, lw=1, color=gray, ls="--")
    for series, name, color in [
        (p, "Put loss", orange),
        (c, "Call value", blue),
        (f, "Trigger probability", teal),
    ]:
        a.plot(x, series, lw=2.4, label=name, color=color)
    a.set(xlim=(-0.6, 2.4), ylim=(-0.04, 1.07), xticks=[-0.5, 0, 0.5, 1, 1.5, 2])
    label(a, "A     Price contact and true triggering", "Log safety margin x")
    key(a, "center right")
    rows = json.loads(Path(__file__).with_name("orbit.json").read_text())
    r = rows[3]
    a = axs[0, 1]
    cols = [blue, teal, orange]
    for rr, color in zip(rows[0:4:2] + [rows[3]], cols, strict=True):
        b, x, j = np.array(rr["wave"]).T
        a.plot(b, j, lw=2.4, color=color, label=f"Rate {rr['rate']:.2f}")
    a.set(xlim=(0.25, 0.69), ylim=(0.08, 0.37), xticks=[0.3, 0.4, 0.5, 0.6])
    label(a, "B     Firing flux against boundary", "Normalized log boundary b")
    key(a, "upper left")
    for a, k, title, ylabel, col in [
        (axs[1, 0], 1, "C     Safety margin during one cycle", "", blue),
        (axs[1, 1], 2, "D     Firing flux during one cycle", "", teal),
    ]:
        b, x, j = np.array(r["wave"]).T
        t = np.linspace(0, r["period"], len(x))

        hit = np.where(x[:-1] * x[1:] < 0)[0]
        cross = np.array(
            [t[i] - x[i] * (t[i + 1] - t[i]) / (x[i + 1] - x[i]) for i in hit]
        )
        neg = [0.0, *cross, r["period"]]
        for start, end in zip(neg[:-1], neg[1:]):
            if np.interp((start + end) / 2, t, x) < 0:
                a.axvspan(start, end, facecolor="#f4d6c1", alpha=0.70)
        if k == 1:
            a.axhline(0, color=gray, ls="--", lw=1)
        a.plot(t, np.array(r["wave"])[:, k], lw=2.6, color=col)
        a.set(
            xlim=(0, r["period"]),
            xticks=[0, 4, 8, 12, 16],
            ylim=(-0.25, 1.02) if k == 1 else (0.08, 0.355),
        )
        label(a, title, "Time in model units   /   slow rate 0.15")
    fig.text(
        0.08,
        0.017,
        "Shading marks negative safety margin. One cycle spans 19.65 model time units.",
        color=gray,
        fontsize=10,
    )
    fig.savefig("dynamics.svg", metadata={"Date": None})
    path = Path("dynamics.svg")
    path.write_text("".join(line.rstrip()+"\n" for line in path.read_text().splitlines()))
    if len(sys.argv) > 1:
        fig.savefig(sys.argv[1], dpi=95)
    plt.close(fig)


if __name__ == "__main__":
    render()
