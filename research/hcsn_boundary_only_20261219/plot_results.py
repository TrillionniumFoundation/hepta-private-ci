"""Render existing QVI API and inherited HAR evidence; no new qualification.

Run from any directory: python3 /path/to/plot_results.py
Requires NumPy and Matplotlib. Outputs and provenance stay in ./figures/.
"""

import hashlib
import json
from pathlib import Path
import platform

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import qvi_boundary_layer as layer
from test_qvi_boundary_layer import physics


ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
OUTPUT = ROOT / "figures"
REVIEW = ROOT / "audit" / "INDEPENDENT_SUMMARY_REVIEW.json"
TEAL, BLUE, ORANGE, PURPLE, GREY = "#087f8c", "#3268a8", "#c46b22", "#7655a5", "#65717b"
LABELS = {"hcsn": "Analytic HCSN", "gelu": "GELU", "lif": "LIF",
          "transformer": "Transformer", "ridge": "Frozen HCSN + ridge"}
COLORS = dict(zip(LABELS, [TEAL, BLUE, PURPLE, ORANGE, GREY]))


def identity(path):
    data = path.read_bytes()
    return {"path": path.relative_to(REPO).as_posix(), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def save(figure, name):
    paths = []
    for suffix in ("png", "svg"):
        path = OUTPUT / f"{name}.{suffix}"
        metadata = ({"Software": "Matplotlib; HCSN plot_results.py"} if suffix == "png"
                    else {"Creator": "HCSN plot_results.py", "Date": None})
        figure.savefig(path, dpi=200, facecolor="white", metadata=metadata)
        paths.append(identity(path))
    plt.close(figure)
    return paths


def finish_axes(axes):
    for axis in axes:
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(alpha=.17, zorder=0)
        axis.tick_params(labelsize=10)


def qvi_figure():
    p = physics()
    reset = p["reset_level"]
    requested = reset + np.linspace(-2., 2., 501)
    inverse = [layer.inverse_boundary(p, float(b)) for b in requested]
    centers = np.array([row["center"] for row in inverse])
    forward = [layer.boundary_map(p, float(c)) for c in centers]
    boundaries = np.array([row["boundary"] for row in forward])
    derivatives = np.array([row["center_derivative"] for row in forward])
    inverse_derivatives = np.array([row["boundary_derivative"] for row in inverse])
    epsilon = float(forward[0]["qvi"]["epsilon"])
    seam = layer.inverse_boundary(p, reset)["center"]
    figure, axes = plt.subplots(1, 3, figsize=(14.4, 5.1))
    figure.subplots_adjust(left=.065, right=.98, bottom=.23, top=.76, wspace=.3)
    figure.suptitle("Input-driven stationary QVI boundary", fontsize=19, y=.97, weight="bold")
    figure.text(.5, .89, "Actual layer API; fixed physics; both regimes; analytic derivative bounds",
                ha="center", fontsize=11, color=GREY)
    for axis, abscissa, split in zip(axes, [centers, centers, requested], [seam, seam, reset]):
        axis.axvspan(abscissa[0], split, color=TEAL, alpha=.06)
        axis.axvspan(split, abscissa[-1], color=PURPLE, alpha=.06)
        axis.axvline(split, color=GREY, linestyle=":", linewidth=1.2)
        axis.set_xlim(abscissa[0], abscissa[-1])

    axes[0].plot(centers, boundaries, color=TEAL, linewidth=2.4)
    axes[0].axhline(reset, color=GREY, linestyle=":", linewidth=1.)
    axes[0].scatter([seam], [reset], color=TEAL, s=30, zorder=5)
    axes[0].annotate(r"$b=H$: $C^1$ seam", (seam, reset), xytext=(-105, 25),
                     textcoords="offset points", fontsize=10,
                     arrowprops={"arrowstyle": "-", "color": GREY})
    axes[0].set(xlabel=r"Reward center $c$", ylabel=r"Optimal boundary $B(c)$",
                title="A   Boundary response")
    axes[0].text(.05, .95, "Positive gap\n$b<H$", transform=axes[0].transAxes,
                 va="top", color=TEAL, fontsize=10)
    axes[0].text(.97, .10, "Immediate cycle\n" + r"$b\geq H$", transform=axes[0].transAxes,
                 va="bottom", ha="right", color=PURPLE, fontsize=10)

    axes[1].plot(centers, derivatives, color=TEAL, linewidth=2.4, label="API derivative")
    axes[1].axhline(epsilon, color=ORANGE, linestyle="--", linewidth=1.3,
                    label=rf"Bounds: $1-q={epsilon:.3f}$ and $1$")
    axes[1].axhline(1., color=ORANGE, linestyle="--", linewidth=1.3)
    axes[1].set(xlabel=r"Reward center $c$", ylabel=r"$dB/dc$", ylim=(0., 1.13),
                title=r"B   Forward: $1-q\leq B'(c)\leq1$")
    axes[1].legend(loc="lower left", frameon=False, fontsize=9)

    axes[2].plot(requested, inverse_derivatives, color=BLUE, linewidth=2.4, label="API derivative")
    axes[2].axhline(1., color=ORANGE, linestyle="--", linewidth=1.3,
                    label=rf"Bounds: $1$ and $1/(1-q)={1/epsilon:.3f}$")
    axes[2].axhline(1 / epsilon, color=ORANGE, linestyle="--", linewidth=1.3)
    axes[2].set(xlabel=r"Boundary $b$", ylabel=r"$d\mathcal{C}/db$",
                ylim=(.5, 1/epsilon + .35), title=r"C   Inverse: $1\leq\mathcal{C}'(b)\leq(1-q)^{-1}$")
    axes[2].legend(loc="upper right", frameon=False, fontsize=9)
    finish_axes(axes)
    figure.text(.065, .10,
                r"Fixed physics: $\mu=0.1$, $\sigma=0.5$, $\rho=0.8$, $r=0.4$, $H=1.0$, $a=1.2$, $K=0.15$.",
                fontsize=10)
    figure.text(.065, .05,
                "Stationary scalar QVI only; the curves do not establish optimality of a nonstationary coupled network.",
                fontsize=9.5, color=GREY)
    return save(figure, "qvi_boundary_and_derivatives"), {
        "physics": p, "sample_count": len(requested),
        "boundary_sampling": "linspace(reset_level - 2, reset_level + 2, 501)",
        "seam_center": seam, "epsilon": epsilon,
        "forward_api": "qvi_boundary_layer.boundary_map",
        "inverse_api": "qvi_boundary_layer.inverse_boundary",
        "scope": "Visualization of actual API outputs and analytic envelopes; no new qualification",
    }


def har_figure():
    review = json.loads(REVIEW.read_text())
    rows = {row["model"]: row for row in review["method_means_recomputed"]}
    figure, axes = plt.subplots(1, 2, figsize=(14.4, 6.8), gridspec_kw={"width_ratios": [1.02, 1.]})
    figure.subplots_adjust(left=.065, right=.98, bottom=.28, top=.76, wspace=.39)
    figure.suptitle("UCI HAR: inherited macro-F1 and complete method cost",
                    fontsize=18, y=.97, weight="bold")
    figure.text(.5, .90, "Inherited analytic-feature benchmark; not new boundary-flow network",
                ha="center", fontsize=12, color="#9b472e", weight="bold")
    text_positions = {"ridge": (1.05, 70.), "gelu": (2.35, 94.2), "lif": (5.3, 81.7),
                      "hcsn": (10.6, 95.6), "transformer": (19.5, 78.)}
    for model, row in rows.items():
        wall, score = row["mean_wall"], 100 * row["mean_f1"]
        axes[0].scatter(wall, score, color=COLORS[model], s=85, edgecolor="white", linewidth=.7, zorder=5)
        axes[0].annotate(f"{LABELS[model]}\n{score:.2f}% | {wall:.2f} s", (wall, score),
                         xytext=text_positions[model], textcoords="data", ha="center", fontsize=9.5,
                         color=COLORS[model],
                         arrowprops={"arrowstyle": "-", "color": COLORS[model], "lw": .8})
    axes[0].set(xscale="log", xlim=(.52, 37.), ylim=(62., 101.),
                xlabel="Mean complete method wall time (seconds; log scale)",
                ylabel="Mean macro-F1 (%)", title="A   Means over 3 fixed training seeds")
    axes[0].set_xticks([.8, 2, 5, 10, 25], labels=["0.8", "2", "5", "10", "25"])

    compared = ["gelu", "lif", "transformer", "ridge"]
    differences = {row["difference"]: row for row in review["comparisons"]}
    for y, model in zip(range(3, -1, -1), compared):
        row = differences["hcsn-minus-" + model]
        point = 100 * row["mean_macro_f1_difference"]
        low, high = np.array(row["descriptive_95_percent_interval"]) * 100
        axes[1].errorbar(point, y, xerr=[[point-low], [high-point]], fmt="o",
                         color=COLORS[model], capsize=4, linewidth=1.8, markersize=6, zorder=4)
        axes[1].annotate(f"{point:+.2f}  [{low:+.2f}, {high:+.2f}]", (max(point, 1.5), y),
                         xytext=(0, 13), textcoords="offset points", ha="center", fontsize=9.5)
    axes[1].axvline(0., color=GREY, linewidth=1.1, linestyle="--")
    axes[1].set(xlim=(-5., 29.), ylim=(-.65, 3.7),
                xlabel="HCSN minus comparator (macro-F1 percentage points)",
                title="B   Paired differences and descriptive 95% intervals")
    axes[1].set_yticks([3, 2, 1, 0], labels=[LABELS[model] for model in compared])
    axes[1].text(.5, -.16, "Negative: comparator higher     Positive: HCSN higher",
                 transform=axes[1].transAxes, ha="center", fontsize=9, color=GREY)
    finish_axes(axes)
    figure.text(.065, .15,
                "Complete method time includes setup, training, validation, checkpointing, model selection, and test.", fontsize=9.5)
    figure.text(.065, .105,
                "Intervals: supplied subject-bootstrap intervals (9 test subjects), conditional on 3 fixed seeds; not seed uncertainty.",
                fontsize=9.5)
    figure.text(.065, .06,
                "Shared environment preparation, one-time qualification, and cloud allocation/reclamation are excluded from these times.",
                fontsize=9.5, color=GREY)
    figure.text(.065, .02, "Preserved summaries only; no new training, timing, or bootstrap resampling.",
                fontsize=9.5, color=GREY)
    return save(figure, "inherited_har_accuracy_cost"), {
        "source_commit": review["source_commit"],
        "method_means": review["method_means_recomputed"],
        "paired_differences": review["comparisons"],
        "interval_scope": "Supplied descriptive 95% subject-bootstrap intervals, 9 test subjects, conditional on 3 fixed training seeds",
        "intervals_are_seed_uncertainty": False, "timing": "Mean complete per-method recorded wall time, seconds",
        "scope": review["scope"],
    }


def main():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.titleweight": "medium", "axes.titlepad": 12,
                         "svg.fonttype": "none", "svg.hashsalt": "hcsn-scientific-plots-v1"})
    OUTPUT.mkdir(exist_ok=True)
    first, qvi = qvi_figure()
    second, har = har_figure()
    reference_root = ROOT.parent / "hcsn_audit_20261219" / "stationary_reset_qvi" / "two_regime_v1"
    sources = [Path(__file__).resolve(), ROOT / "qvi_boundary_layer.py", ROOT / "test_qvi_boundary_layer.py",
               ROOT / "QUASISTATIC_QVI_BOUNDARY_ZH.md", REVIEW, REVIEW.with_name("HAR_SUMMARY_REVIEW_ZH.md"),
               reference_root / "two_regime.py", reference_root / "stationary_reset_qvi.py"]
    manifest = {
        "schema": "hcsn.boundary_only.scientific_figures.v1",
        "scope": "Visualization of existing analytic API and inherited summaries; no new numerical qualification or training",
        "reproduce": "python3 research/hcsn_boundary_only_20261219/plot_results.py",
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "matplotlib": matplotlib.__version__, "backend": matplotlib.get_backend()},
        "render": {"png_dpi": 200, "svg_text": "editable", "svg_hashsalt": "hcsn-scientific-plots-v1"},
        "sources": [identity(path) for path in sources], "outputs": first + second,
        "qvi": qvi, "har": har,
    }
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"outputs": [row["path"] for row in manifest["outputs"]],
                      "manifest": (OUTPUT / "manifest.json").relative_to(REPO).as_posix()}, indent=2))


if __name__ == "__main__":
    main()
