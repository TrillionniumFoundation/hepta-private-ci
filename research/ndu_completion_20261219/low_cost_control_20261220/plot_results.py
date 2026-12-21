"""Four-panel research figure from frozen exact-law outputs; no new selection."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(args):
    run, prior, out = map(Path, (args.run, args.prior_run, args.output))
    result, old = read(run / "test/scores/summary.json"), read(prior / "test/scores/summary.json")
    bootstrap = read(run / "analysis/bootstrap.json")
    seeds = ("1103", "2207", "3301")
    def selected(source, arm):
        return [source["seeds"][s]["policies"][source["seeds"][s]["selected"][arm]] for s in seeds]
    policies = {"Prior actor (1,536)": selected(result, "original"), "Raw confidence (288)": selected(old, "confidence"),
                "Scaled state (288)": selected(result, "state"), "Scaled blind (288)": selected(result, "blind"),
                "Scaled confidence (288)": selected(result, "confidence")}
    reference = selected(result, "static")
    colors, markers = ["#7b8794", "#acb5bd", "#396ba3", "#9275ad", "#087e7a"], ["o", "s", "^"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5, "axes.titlesize": 13,
        "axes.titleweight": "bold", "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#84909a", "axes.labelcolor": "#26333d", "text.color": "#26333d",
        "xtick.color": "#42515d", "ytick.color": "#42515d", "savefig.facecolor": "white", "svg.fonttype": "none"})
    fig, axes = plt.subplots(2, 2, figsize=(15.6, 10.4), facecolor="white")
    fig.subplots_adjust(left=.145, right=.975, bottom=.17, top=.86, wspace=.30, hspace=.39)
    fig.suptitle("Fixed-generator control after train-only coordinate scaling", fontsize=19, weight="bold", y=.97)
    fig.text(.145, .921, "Same 96 x 3 deployment class for new actors | 288 Linear MACs per decision | Three fixed generator seeds", fontsize=11)
    ax = axes[0, 0]
    for row, ((name, values), color) in enumerate(zip(policies.items(), colors)):
        delta = np.array([v["utility"] - b["utility"] for v, b in zip(values, reference)])
        ax.barh(row, delta.mean(), height=.56, color=color, alpha=.22)
        for j, (value, marker) in enumerate(zip(delta, markers)):
            ax.scatter(value, row + (j - 1) * .14, marker=marker, color=color, s=39, zorder=3)
        edge = delta.max() + .0011 if delta.mean() >= 0 else delta.min() - .0011
        ax.text(edge, row, f"{delta.mean():+.4f}", va="center", ha="left" if delta.mean() >= 0 else "right", fontsize=9)
    ax.axvline(0, color="#53616c", linewidth=1, linestyle="--")
    ax.set(yticks=np.arange(5), yticklabels=list(policies), xlim=(-.025, .027), ylim=(4.65, -.65), xlabel="Net utility difference, delta J")
    ax.set_title("A  Net utility versus fixed T", loc="left", pad=13)
    ax.grid(axis="x", color="#e8edf0", zorder=0)
    ax.legend(handles=[Line2D([], [], color="#45545f", marker=m, linestyle="", label=s) for s, m in zip(seeds, markers)],
              title="Generator seed", loc="upper right", frameon=False, fontsize=8, title_fontsize=8)
    ax = axes[0, 1]
    points = {name: (np.mean([v["expected_macs"] for v in values]), np.mean([v["G"] for v in values])) for name, values in policies.items()}
    for (name, point), color in zip(points.items(), colors):
        ax.scatter(*point, s=88, color=color, edgecolor="white", linewidth=1, zorder=3)
    fixed = (np.mean([v["expected_macs"] for v in reference]), np.mean([v["G"] for v in reference]))
    ax.scatter(*fixed, s=85, marker="D", color="#253541", edgecolor="white", zorder=4)
    labels = [(points["Scaled confidence (288)"], "Scaled confidence", (-4, 15)),
              (points["Scaled state (288)"], "Scaled state", (8, 17)),
              (points["Scaled blind (288)"], "Raw confidence / scaled blind", (-2, -30)),
              (points["Prior actor (1,536)"], "Prior actor", (-50, -25)), (fixed, "Fixed T", (-40, -25))]
    for point, label, offset in labels:
        ax.annotate(label, point, xytext=offset, textcoords="offset points", fontsize=9,
                    arrowprops=dict(arrowstyle="-", color="#a5afb7", linewidth=.8))
    ax.set(xlabel="Mean Linear MACs per input", ylabel="Expected terminal quality, G", xlim=(7100, 12600), ylim=(.6258, .6410))
    ax.set_title("B  Quality and computation", loc="left", pad=13)
    ax.grid(color="#e8edf0")
    ax.text(.04, .91, "Confidence: -16.43% MACs; +0.00917 G", transform=ax.transAxes, fontsize=9, color=colors[-1])
    ax = axes[1, 0]
    route_colors = ["#128782", "#3e72a6", "#edaa49", "#ab759e", "#6b6b75"]
    route_names = ("STOP", "T", "TI", "I", "IT")
    route_rows = [selected(result, arm) for arm in ("confidence", "state", "blind", "static")]
    for row, values in enumerate(route_rows):
        left = 0.
        for route, color in zip(route_names, route_colors):
            width = 100 * np.mean([v["route_probability_" + route] for v in values])
            ax.barh(row, width, left=left, color=color, height=.58, edgecolor="white", linewidth=.25)
            if width >= 7:
                ax.text(left + width / 2, row, f"{width:.1f}%", ha="center", va="center", color="white", fontsize=10)
            left += width
    ax.set(yticks=np.arange(4), yticklabels=["Scaled confidence", "Scaled state", "Scaled blind", "Fixed T"],
           ylim=(3.6, -.6), xlim=(0, 100), xlabel="Mean terminal-route probability (%)")
    ax.set_title("C  Routes of fixed policies", loc="left", pad=13)
    ax.legend(handles=[Line2D([], [], color=c, linewidth=7, label=r) for r, c in zip(route_names, route_colors)],
              ncol=5, loc="lower center", bbox_to_anchor=(.5, -.32), frameon=False, fontsize=9)
    ax = axes[1, 1]
    with np.load(run / "analysis/bootstrap_arrays.npz", allow_pickle=False) as data:
        values = data["exact_law_per_input"][:, 0]
    bound = max(abs(values.min()), abs(values.max()))
    counts, bins = np.histogram(values, bins=np.linspace(-bound, bound, 31))
    centers = (bins[:-1] + bins[1:]) / 2
    ax.bar(centers, counts, width=np.diff(bins) * .94, color=np.where(centers < 0, "#c98980", "#54a39a"), alpha=.9)
    info = bootstrap["results"]["exact_law"]["delta_J"]
    mean, (low, high) = info["mean"], info["interval"]
    ax.axvline(0, color="#54616c", linestyle="--", linewidth=1)
    ax.axvline(mean, color="#075e5a", linestyle=":", linewidth=1.4)
    top = max(counts) * 1.12
    ax.errorbar(mean, top, xerr=[[mean - low], [high - mean]], fmt="D", color="#075e5a", capsize=4, markersize=5)
    ax.text(.03, .96, "282 positive / 78 negative inputs\nMean +0.01655; descriptive 95% interval\n[+0.01287, +0.02024]", transform=ax.transAxes, va="top", fontsize=9,
            bbox=dict(boxstyle="round,pad=.4", facecolor="white", edgecolor="#dbe2e6", alpha=.95))
    ax.set(xlabel="Per-input delta J (three-seed mean)", ylabel="Inputs", ylim=(0, max(counts) * 1.55))
    ax.set_title("D  Paired utility across inputs", loc="left", pad=13)
    ax.grid(axis="y", color="#e8edf0", zorder=0)
    fig.text(.145, .048, "360 reused development inputs | Frozen generators | 320-leaf expectation | Input-ID bootstrap: 20,000 draws", fontsize=10)
    fig.text(.145, .024, "Fixed validation choices. MACs count Linear operations only. Descriptive intervals are not independent generalization evidence.", fontsize=9, color="#5c6b76")
    out.mkdir(parents=True, exist_ok=True)
    outputs = [out / ("preconditioned_control_20261220." + ext) for ext in ("png", "svg")]
    for path in outputs:
        if path.exists():
            raise FileExistsError(path)
        fig.savefig(path, dpi=220)
    plt.close(fig)
    with (out / "preconditioned_control_manifest.json").open("x") as handle:
        json.dump(dict(source_sha256=sha(Path(__file__)), numpy_version=np.__version__, matplotlib_version=matplotlib.__version__,
            inputs={str(p): sha(p) for p in (run / "test/scores/summary.json", prior / "test/scores/summary.json",
                                            run / "analysis/bootstrap.json", run / "analysis/bootstrap_arrays.npz")},
            outputs={p.name: sha(p) for p in outputs}), handle, indent=2, sort_keys=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "prior-run", "output"):
        parser.add_argument("--" + name, required=True)
    render(parser.parse_args())
