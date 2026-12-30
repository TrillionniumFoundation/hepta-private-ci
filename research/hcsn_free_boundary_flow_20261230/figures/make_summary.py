"""Reproduce a three-panel scientific figure from saved, unmodified results.

Run from any directory: python /path/to/figures/make_summary.py
Only this directory receives outputs. No experiments or training are rerun.
"""

import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np


HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[1]
INPUTS = {
    "resolvent": STUDY / "RESOLVENT_RESULTS.json",
    "memory": STUDY / "THETA_PROJECTION_RESULTS.json",
    "flow": STUDY / "TIME_FLOW_RESULTS.local.v2.json",
    "flow_protocol": ROOT / "tools/hcsn/time_ordered_flow_20261230/PROTOCOL.json",
}
BLUE = "#2166ac"
ORANGE = "#ce7b22"
RED = "#aa4052"
INK = "#202b3b"
GRAY = "#627080"


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    raw = {name: path.read_bytes() for name, path in INPUTS.items()}
    data = {name: json.loads(value) for name, value in raw.items()}
    timings = data["resolvent"]["timings"]
    ell = sorted(timings, key=float)
    assert ell == ["0.0", "0.01", "0.1"]
    old = np.array([timings[x]["A7_median_seconds_per_value_and_jacobian"] for x in ell])
    new = np.array([timings[x]["resolvent_median_seconds_per_value_and_jacobian"] for x in ell])
    speed_ratio = old / new
    comparisons = sorted(data["memory"]["comparisons"], key=lambda x: x["construction"]["modes"])
    modes = np.array([x["construction"]["modes"] for x in comparisons])
    assert modes.tolist() == [41, 71, 109, 201]
    assert all(x["geometric_modes"] == n for x, n in zip(comparisons, modes))
    q4 = np.array([x["variable_sample_max_abs_error"] for x in comparisons])
    geometric = np.array([x["geometric_sample_max_abs_error"] for x in comparisons])
    certified = [x for x in comparisons if "uniform_bound" in x]
    cert_modes = [x["construction"]["modes"] for x in certified]
    bounds = [x["uniform_bound"]["uniform_error_upper"] for x in certified]
    assert cert_modes == [41, 71, 109]
    trajectories = sorted(data["flow"]["trajectories"], key=lambda x: x["case"])
    assert len(trajectories) == 36 and len({x["case"] for x in trajectories}) == 36
    regime_names = data["flow_protocol"]["dynamic_validation"]["regimes"]
    assert sha256(raw["flow_protocol"]) == data["flow"]["source_sha256"]["PROTOCOL.json"]
    assert regime_names == ["in-domain ramps", "long intervals", "reversed fast ramps"]
    assert all(x["l1_error_coarse"] > 0 and x["l1_error_adaptive"] > 0 for x in trajectories)
    assert all(x["coarse_propagation_seconds"] > 0 for x in trajectories)

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "axes.labelsize": 11,
        "axes.titlesize": 14, "axes.titleweight": "bold", "axes.labelcolor": INK,
        "text.color": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.edgecolor": "#a9b1bb", "axes.spines.top": False,
        "axes.spines.right": False, "svg.fonttype": "none",
        "svg.hashsalt": "hcsn-operator-summary-20261230", "savefig.facecolor": "white",
    })
    fig = plt.figure(figsize=(20, 7.5), facecolor="white")
    grid = fig.add_gridspec(1, 3, left=0.055, right=0.985, top=0.79,
                           bottom=0.33, wspace=0.37, width_ratios=[0.9, 1.12, 1.48])
    axes = [fig.add_subplot(grid[0, i]) for i in range(3)]
    fig.suptitle("HCSN operator studies: measured benefits and costs", x=0.055,
                 ha="left", y=0.975, fontsize=21, fontweight="bold")
    fig.text(0.055, 0.922,
             "Separate numerical modules and execution environments; these are not same-task architecture or training rankings.",
             fontsize=12, color=GRAY)

    ax = axes[0]
    ax.set_title("a  Equity resolvent timing", loc="left", pad=30)
    ax.text(0, 1.035, "Scalar value + Jacobian; median over 5 batches", transform=ax.transAxes,
            fontsize=10, color=GRAY)
    bars = ax.bar(range(3), speed_ratio, width=0.57,
                  color=[BLUE if x >= 1 else RED for x in speed_ratio], zorder=3)
    bars[1].set_hatch("///")
    ax.axhline(1, color=GRAY, linestyle="--", linewidth=1.2, zorder=2)
    for bar, ratio in zip(bars, speed_ratio):
        ax.annotate(f"{ratio:.3f}x", (bar.get_x()+bar.get_width()/2, ratio),
                    xytext=(0, 8), textcoords="offset points", ha="center", fontweight="bold")
    ax.set_xticks(range(3), ["0", "0.01", "0.10"])
    ax.set_xlabel(r"Liquidity parameter $\ell$")
    ax.set_ylabel("A7 time / resolvent time\n(above 1: resolvent faster)")
    ax.set_ylim(0, 1.73)
    ax.set_yticks([0, 0.5, 1, 1.5])
    ax.grid(axis="y", color="#e3e7eb", zorder=0)

    ax = axes[1]
    ax.set_title("b  Positive memory kernels", loc="left", pad=30)
    ax.text(0, 1.035, "Same state count; lower error is better", transform=ax.transAxes,
            fontsize=10, color=GRAY)
    ax.plot(modes, q4, "o-", color=BLUE, markersize=6.5, linewidth=1.8, label="Q4: sampled error")
    ax.plot(modes, geometric, "s-", color=ORANGE, markersize=6, linewidth=1.8,
            label="Geometric: sampled error")
    ax.plot(cert_modes, bounds, "^--", color=BLUE, markerfacecolor="white",
            markeredgewidth=1.6, markersize=8, linewidth=1.4, label="Q4: all-time upper bound")
    ax.set_yscale("log")
    ax.set_ylim(8e-12, 1.6e-3)
    ax.set_yticks([1e-3, 1e-5, 1e-7, 1e-9, 1e-11])
    ax.set_xticks(modes)
    ax.set_xlabel("Number of memory states")
    ax.set_ylabel("Absolute kernel error")
    ax.grid(axis="y", color="#e3e7eb", which="major")
    ax.legend(loc="upper right", fontsize=9, frameon=True, facecolor="white",
              edgecolor="#e0e4e8", framealpha=0.96)

    ax = axes[2]
    ax.set_title("c  Time-varying probability flow", loc="left", pad=30)
    ax.text(0, 1.035, "36 paired final distributions; all trajectories shown", transform=ax.transAxes,
            fontsize=10, color=GRAY)
    regimes = []
    for regime in range(3):
        group = [x for x in trajectories if x["regime"] == regime]
        assert len(group) == 12
        coarse = np.array([x["l1_error_coarse"] for x in group])
        adaptive = np.array([x["l1_error_adaptive"] for x in group])
        jitter = np.linspace(-0.065, 0.065, len(group))
        for i in range(len(group)):
            ax.plot([regime-0.22+jitter[i], regime+0.22+jitter[i]],
                    [coarse[i], adaptive[i]], color="#aeb8c3", alpha=0.75, linewidth=0.9,
                    zorder=1)
        ax.scatter(regime-0.22+jitter, coarse, color=ORANGE, marker="s", s=24, zorder=3)
        ax.scatter(regime+0.22+jitter, adaptive, color=BLUE, marker="o", s=25, zorder=3)
        coarse_time = sum(x["coarse_propagation_seconds"] for x in group)
        planning = sum(x["planning_seconds"] for x in group)
        execution = sum(x["adaptive_propagation_seconds"] for x in group)
        ratio = (planning+execution)/coarse_time
        regimes.append({"regime": regime, "name": regime_names[regime], "count": len(group),
                        "case_ids": [x["case"] for x in group],
                        "lower_adaptive_error": int(sum(adaptive < coarse)),
                        "higher_adaptive_error": int(sum(adaptive > coarse)),
                        "equal_error": int(sum(adaptive == coarse)),
                        "higher_adaptive_total_cost": sum(
                            x["planning_seconds"]+x["adaptive_propagation_seconds"]
                            > x["coarse_propagation_seconds"] for x in group),
                        "summed_coarse_seconds": coarse_time, "summed_planning_seconds": planning,
                        "summed_adaptive_propagation_seconds": execution,
                        "total_time_ratio_adaptive_over_coarse": ratio})
        ax.text(regime, 0.45, f"{len(group)} pairs", ha="center", fontsize=9.5, color=GRAY)
    ax.set_yscale("log")
    ax.set_ylim(1e-5, 0.72)
    ax.set_xlim(-0.48, 2.48)
    ax.set_xticks([0, 1, 2], ["In-domain\nramps", "Long\nintervals", "Reversed fast\nramps"])
    ax.set_yticks([1e-1, 1e-2, 1e-3, 1e-4, 1e-5])
    ax.set_ylabel(r"Final-distribution $L^1$ error vs ODE")
    ax.grid(axis="y", color="#e3e7eb", which="major")
    handles = [Line2D([], [], marker="s", color=ORANGE, linestyle="none", label="Coarse (left)"),
               Line2D([], [], marker="o", color=BLUE, linestyle="none", label="Adaptive (right)")]
    ax.legend(handles=handles, loc="lower right", fontsize=9, frameon=True,
              facecolor="white", edgecolor="#e0e4e8", framealpha=0.96)

    footers = [
        (f"Negative result: resolvent is {new[1]/old[1]:.2f}x slower at ell = 0.01.\n"
         "Each ratio uses its own matched A7 evaluation.\n"
         "Timings are not network training measurements."),
        ("Geometry wins at 41, 71 and 109 states.\n"
         "Q4 wins at 201 states on the sampled grid only.\n"
         "7,003 evaluation times; no all-time bound at 201."),
        ("Adaptive / coarse total time, in regime order:\n"
         + "  |  ".join(f"{x['total_time_ratio_adaptive_over_coarse']:.2f}x" for x in regimes)
         + "\nTotal includes planning + propagation; "
         + f"{sum(x['higher_adaptive_total_cost'] for x in regimes)}/36 cases cost more."),
    ]
    for axis, footer in zip(axes, footers):
        fig.text(axis.get_position().x0, 0.218, footer, fontsize=10.5,
                 va="top", linespacing=1.5, color=RED if axis is axes[2] else INK)
    fig.text(0.055, 0.075,
             "All-time bounds apply to exact-real mixtures of stored F64 parameters; plotted flow errors are numerical comparisons to an ODE reference.",
             fontsize=10.2, color=GRAY)
    fig.text(0.055, 0.039,
             "Sources: RESOLVENT_RESULTS.json | THETA_PROJECTION_RESULTS.json | TIME_FLOW_RESULTS.local.v2.json.  SHA256 and transformations: source_manifest.json",
             fontsize=9.8, color=GRAY)

    # Catch changed inputs before writing a figure that would no longer match them.
    assert all(path.read_bytes() == raw[name] for name, path in INPUTS.items())
    metadata = {"Title": "HCSN operator studies: measured benefits and costs",
                "Description": "Three separate numerical comparisons, not an architecture ranking."}
    fig.savefig(HERE / "summary.png", dpi=160, metadata=metadata,
                pil_kwargs={"optimize": True, "compress_level": 9})
    fig.savefig(HERE / "summary.svg", metadata={**metadata, "Date": "2026-12-30"})
    plt.close(fig)
    manifest = {
        "schema": "hepta.hcsn.summary-figure.v1", "study_date": "2026-12-30",
        "inputs": {name: {"path": str(path.relative_to(ROOT)), "sha256": sha256(raw[name]),
                           "bytes": len(raw[name])} for name, path in INPUTS.items()},
        "plot_source": {"path": str(Path(__file__).relative_to(ROOT)),
                        "sha256": sha256(Path(__file__).read_bytes())},
        "plot_environment": {"matplotlib": matplotlib.__version__, "numpy": np.__version__},
        "panel_a": {"formula": "A7 median seconds / resolvent median seconds",
                    "liquidity": [float(x) for x in ell], "ratios": speed_ratio.tolist(),
                    "resolvent_slower_profiles": [float(x) for x, r in zip(ell, speed_ratio) if r < 1],
                    "aggregation": "median values already stored in the result; 5 batches of 18 calls",
                    "execution_environment": data["resolvent"]["runtime"]},
        "panel_b": {"modes": modes.tolist(), "q4_sampled_errors": q4.tolist(),
                    "geometric_sampled_errors": geometric.tolist(),
                    "certified_modes": cert_modes, "all_time_upper_bounds": bounds,
                    "geometry_selection_candidates": 121, "evaluation_log_time_points": 7003,
                    "no_all_time_bound_computed_for_modes": [201],
                    "sampled_winners": ["Q4" if a < b else "geometric" for a, b in zip(q4, geometric)],
                    "execution_environment": data["memory"]["environment"]},
        "panel_c": {"displayed_pairs": len(trajectories), "omitted_pairs": 0,
                    "jitter": "deterministic horizontal separation only; each connection preserves case identity",
                    "time_ratio_formula": "sum(planning + adaptive propagation) / sum(coarse propagation)",
                    "regimes": regimes, "execution_environment": data["flow"]["environment"]},
        "scope": "Different numerical modules and environments; not same-task architecture or training rankings.",
        "outputs": {name: {"sha256": sha256((HERE/name).read_bytes()),
                            "bytes": (HERE/name).stat().st_size} for name in ["summary.png", "summary.svg"]},
    }
    (HERE / "source_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"outputs": manifest["outputs"], "displayed_pairs": len(trajectories),
                      "total_time_ratios": [x["total_time_ratio_adaptive_over_coarse"] for x in regimes]}))


if __name__ == "__main__":
    main()
