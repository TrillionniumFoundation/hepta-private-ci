"""Plot saved renewal observations; never evaluate the scientific operator."""

import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, NullLocator


HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "cloud/colab_renewal/renewal.json"
EXPECTED = "2c1430ec188fdc507fd890de73da7ed9e37ee77e9b862916226970c578c007c2"
content = RAW.read_bytes()
if hashlib.sha256(content).hexdigest() != EXPECTED:
    raise ValueError("pinned raw result changed")
data = json.loads(content)
if data["checks"] != 568 or not data["all_passed"]:
    raise ValueError("unexpected saved qualification")

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.labelcolor": "#263241", "text.color": "#263241",
                     "axes.titleweight": "bold", "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 3, figsize=(15.6, 4.9), constrained_layout=True)
fig.patch.set_facecolor("#f5f7fb")
for ax in axes:
    ax.set_facecolor("white")
    ax.grid(axis="y", alpha=.2)

by_name = {row["name"]: row for row in data["cases"]}
colors = ["#275dad", "#11857d", "#d47b28"]
for name, label, color in zip(("negative_drift", "neutral", "positive_drift"),
                              ("drift -0.5", "drift 0", "drift +0.5"), colors):
    row = by_name[name]
    n = row["count_upper_bound"]
    axes[0].plot(range(1, n+1), row["tail_count_probabilities"][:n],
                 marker="o", markersize=4, linewidth=2, label=label, color=color)
axes[0].set(yscale="log", xlabel="Spike number n", ylabel="P(N at T >= n)",
            title="A  Actual reset-count distribution")
axes[0].xaxis.set_major_locator(MaxNLocator(integer=True))
axes[0].legend(frameon=False, fontsize=9, loc="lower left")
axes[0].text(.04, .59, "x=0.5, sigma=0.75, r=0.25, T=2", transform=axes[0].transAxes,
             va="top", fontsize=9)

errors = sorted([(max(row["derivative_scaled_errors"].values()), row["name"])
                 for row in data["cases"]], reverse=True)[:6]
short = {"fast_low_noise": "Fast / low noise", "small_negative_noise": "Low noise / negative",
         "nearly_deterministic_drift": "Nearly deterministic", "negative_drift": "Negative drift",
         "one_possible_spike": "One possible spike", "high_diffusion": "High diffusion"}
labels = [short.get(name, name.replace("_", " ")) for _, name in errors]
axes[1].barh(range(6), [value for value, _ in errors], color="#69529d", height=.61)
axes[1].set_yticks(range(6), labels, fontsize=9)
axes[1].invert_yaxis()
axes[1].set(xscale="log", xlim=(1e-16, 1e-9), xlabel="Scaled derivative difference",
            title="B  Six largest errors / 20 cases")
axes[1].axvline(2e-10, color="#bb4c49", linestyle="--", linewidth=1.5)
axes[1].text(2e-10, 2.5, " frozen gate 2e-10", ha="right", va="center",
             rotation=90, fontsize=9, color="#bb4c49")
axes[1].xaxis.set_minor_locator(NullLocator())
axes[1].grid(axis="x", alpha=.2)

inv = data["inverse_controls"]
calls = [row["result"]["forward_evaluations"] for row in inv]
bars = axes[2].bar(range(4), calls, width=.58, color=["#275dad", "#11857d", "#d47b28", "#69529d"])
axes[2].bar_label(bars, padding=4, fontsize=11)
axes[2].set_xticks(range(4), ["negative", "neutral", "positive", "other\nwindow"])
axes[2].set(ylim=(0, 69), ylabel="Actual forward evaluations", title="C  Drift inversion has a cost")
axes[2].text(.5, .95, "228 forward evaluations total; 0 backward", ha="center", va="top",
             transform=axes[2].transAxes, fontsize=9)
fig.suptitle("HCSN first-passage renewal  |  one frozen Colab CPU qualification", fontsize=15)
fig.supxlabel("Saved observations only. 568 checks passed; numerical qualification is separate from training quality.",
              fontsize=10, color="#526175")
for suffix in ("png", "svg"):
    fig.savefig(HERE / ("renewal." + suffix), dpi=170, facecolor=fig.get_facecolor())
plt.close(fig)
print(json.dumps({"input_sha256": EXPECTED, "outputs": [{"name": "renewal." + suffix,
      "bytes": (HERE / ("renewal." + suffix)).stat().st_size,
      "sha256": hashlib.sha256((HERE / ("renewal." + suffix)).read_bytes()).hexdigest()}
      for suffix in ("png", "svg")]}, indent=2))
