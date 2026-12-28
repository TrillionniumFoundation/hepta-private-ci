"""Analytic illustration of the endpoint-identifiability example; no data fit."""
from pathlib import Path
import hashlib
import json
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
depth = np.linspace(0, 1, 801)
rate = math.log(2)
fields = [(-2., "#0072B2"), (0., "#009E73"), (2., "#D55E00")]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                    "axes.spines.top": False, "axes.spines.right": False,
                    "svg.hashsalt": "pft-field-boundary-20261221"})
fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.8), constrained_layout=True)
for amplitude, color in fields:
    theta = rate+amplitude*np.sin(2*np.pi*depth)
    state = np.exp(rate*depth+amplitude*(1-np.cos(2*np.pi*depth))/(2*np.pi))
    style = "-" if amplitude == 0 else "--"
    energy = rate**2/2+amplitude**2/4
    label = f"a = {amplitude:g}; energy = {energy:.3f}"
    axes[0].plot(depth, state, color=color, linestyle=style, linewidth=2.3)
    axes[1].plot(depth, theta, color=color, linestyle=style, linewidth=2.3, label=label)
axes[0].scatter([0, 1], [1, 2], color="#172B4D", zorder=5, s=40)
axes[0].annotate("Known input: x = 1", (0, 1), (0.04, .72), fontsize=10)
axes[0].annotate("Known output: y = 2", (1, 2), (.57, 2.16), fontsize=10,
                 bbox={"facecolor": "white", "edgecolor": "none", "alpha": .9},
                 arrowprops={"arrowstyle": "->", "color": "#172B4D", "lw": .9})
axes[0].set(title="A  Different activation paths", ylabel="Activation X(s)", ylim=(.5, 2.75))
axes[1].axhline(rate, color="#172B4D", linewidth=.8, alpha=.35)
axes[1].set(title="B  Different smooth parameter fields", ylabel="Parameter field theta(s)", ylim=(-1.65, 3.8))
axes[1].legend(loc="upper right", fontsize=9, frameon=False)
for axis in axes:
    axis.set(xlabel="Network depth s", xlim=(-.02, 1.02))
    axis.grid(axis="y", color="#D5DEE6", linewidth=.65, alpha=.65)
fig.suptitle("Identical endpoints do not identify the historical parameter field", fontsize=15)
fig.savefig(HERE/"FIELD_BOUNDARY_EXAMPLE.png", dpi=180, facecolor="white")
fig.savefig(HERE/"FIELD_BOUNDARY_EXAMPLE.svg", facecolor="white", metadata={"Date": None})
plt.close(fig)
svg = HERE/"FIELD_BOUNDARY_EXAMPLE.svg"
svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines())+"\n")
receipt = {"schema": "pft.analytic-field-boundary-figure.v1", "model_calls": 0,
           "candidate_fits": 0, "type": "analytic illustration, not an empirical training result",
           "x": 1, "y": 2, "amplitudes": [-2, 0, 2],
           "theta": "log(2)+a*sin(2*pi*s)",
           "X": "exp(s*log(2)+a*(1-cos(2*pi*s))/(2*pi))",
           "energy": "log(2)^2/2+a^2/4",
           "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "files": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                     for p in (HERE/"FIELD_BOUNDARY_EXAMPLE.png", HERE/"FIELD_BOUNDARY_EXAMPLE.svg")}}
(HERE/"FIGURE_RECEIPT.json").write_text(json.dumps(receipt, indent=2)+"\n")
