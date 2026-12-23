"""Render the frozen scalar fixed-H model; contains no training experiment."""
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mpmath
import numpy as np
import scipy

DIRECTORY = Path(__file__).resolve().parent
REPOSITORY = DIRECTORY.parents[1]
SOURCE = REPOSITORY / "tools/hcsn/fixed_upper_cost_20261222/fixed_upper.py"

# Declared sampling choices, fixed before evaluation; there is no selection loop.
COST_RANGE = (0.01, 3.0)
FIELD_COSTS = (0.05, 0.2, 0.8)
COST_POINTS, FIELD_POINTS, DIFFERENCE_POINTS = 201, 401, 17
DIFFERENCE_RELATIVE_STEP = 1e-5
PHYSICAL_X_MIN = -1.5
FIGURE_SIZE, DPI = (14.5, 5.3), 220


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    source_hash = sha256(SOURCE)
    spec = importlib.util.spec_from_file_location("fixed_upper_figure_reference", SOURCE)
    reference = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = reference
    spec.loader.exec_module(reference)
    model = reference.FixedUpperModel()
    costs = np.geomspace(*COST_RANGE, COST_POINTS)
    solutions = [model.solve_cost(float(cost)) for cost in costs]
    boundaries = np.array([item.boundary for item in solutions])
    derivatives = np.array([item.db_dcost for item in solutions])
    x = np.linspace(PHYSICAL_X_MIN, model.upper, FIELD_POINTS)
    selected = [model.solve_cost(cost) for cost in FIELD_COSTS]

    difference_costs = np.geomspace(*COST_RANGE, DIFFERENCE_POINTS)
    numerical, analytic = [], []
    for cost in difference_costs:
        step = DIFFERENCE_RELATIVE_STEP * cost
        plus = model.solve_cost(float(cost + step)).boundary
        minus = model.solve_cost(float(cost - step)).boundary
        numerical.append((plus - minus) / (2 * step))
        analytic.append(model.solve_cost(float(cost)).db_dcost)
    numerical, analytic = np.asarray(numerical), np.asarray(analytic)
    relative_discrepancy = float(np.max(np.abs(numerical - analytic) / np.abs(analytic)))

    colors = ("#0072B2", "#D55E00", "#009E73")
    style = {
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.labelsize": 10, "axes.titlesize": 11, "axes.titleweight": "bold",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#536170", "axes.linewidth": 0.7,
        "xtick.labelsize": 9, "ytick.labelsize": 9,
        "mathtext.fontset": "dejavusans", "svg.hashsalt": "hepta-fixed-upper-20261222",
    }
    with plt.rc_context(style):
        fig, axes = plt.subplots(1, 3, figsize=FIGURE_SIZE)
        fig.subplots_adjust(left=0.055, right=0.985, bottom=0.205, top=0.755, wspace=0.34)
        for axis in axes:
            axis.grid(axis="y", color="#E6EBF0", linewidth=0.6)
            axis.set_axisbelow(True)

        axis = axes[0]
        axis.plot(costs, boundaries, color="#173A5E", linewidth=2)
        axis.axhline(model.reset, color="#7A8792", linestyle=(0, (3, 3)), linewidth=0.9)
        for cost, solution, color in zip(FIELD_COSTS, selected, colors):
            axis.scatter(cost, solution.boundary, color=color, s=30, zorder=4)
        axis.text(0.98, 0.98, "$b(K)<R=0.2$", transform=axis.transAxes,
                  ha="right", va="top", fontsize=9, color="#536170")
        axis.text(0.04, 0.08, "$K_H'(b)<0$", transform=axis.transAxes,
                  fontsize=13, color="#173A5E")
        axis.set(title="A  Compatible cost–boundary inverse", xlabel="Intervention cost $K$",
                 ylabel="Physical boundary $b(K)$")

        axis = axes[1]
        for cost, solution, color in zip(FIELD_COSTS, selected, colors):
            fields = model.fields(solution.boundary)
            axis.plot(x, [fields.normalized_call(float(t)) for t in x],
                      color=color, linewidth=1.8, label=f"$K={cost:g}$")
            axis.plot(x, [fields.risk(float(t)) for t in x], color=color,
                      linewidth=1.6, linestyle=(0, (4, 2)))
            axis.scatter(solution.boundary, 0, color=color, s=20, zorder=4)
        axis.text(0.035, 0.97, "Solid: normalized Call\nDashed: Risk", transform=axis.transAxes,
                  va="top", fontsize=8.8, color="#344556")
        axis.legend(loc="upper left", bbox_to_anchor=(0.01, 0.82), fontsize=8.6,
                    frameon=True, facecolor="white", edgecolor="white", framealpha=0.95)
        axis.set(title="B  Stationary dual-channel fields", xlabel="Physical coordinate $x$",
                 ylabel="Dimensionless field", xlim=(PHYSICAL_X_MIN, model.upper), ylim=(-0.035, 1.035))

        axis = axes[2]
        axis.plot(costs, derivatives, color="#173A5E", linewidth=2, label="Analytic implicit derivative")
        axis.plot(difference_costs, numerical, linestyle="none", marker="o", markersize=4.6,
                  markerfacecolor="white", markeredgecolor="#D55E00", markeredgewidth=1.1,
                  label="Independent centered difference", clip_on=False)
        axis.text(0.04, 0.97, "$h=10^{-5}K$\nMaximum relative discrepancy\n"
                  + f"{relative_discrepancy:.2e}", transform=axis.transAxes,
                  va="top", fontsize=8.8, color="#344556", linespacing=1.5)
        axis.legend(loc="lower right", fontsize=8.1, frameon=False)
        axis.set(title="C  Boundary sensitivity", xlabel="Intervention cost $K$",
                 ylabel="Sensitivity $db/dK$")

        for axis in (axes[0], axes[2]):
            axis.set_xscale("log")
            axis.set_xlim(COST_RANGE)
            axis.set_xticks([0.01, 0.1, 1, 3], ["0.01", "0.1", "1", "3"])
        fig.text(0.055, 0.955, "Fixed upper-wall cost–boundary operators",
                 fontsize=17, weight="bold", color="#173A5E")
        fig.text(0.055, 0.900, "Scalar stationary reference · default physical parameters",
                 fontsize=10.5, color="#344556")
        fig.text(0.055, 0.852,
                 r"$\mu=-0.5,\ D=0.03125,\ r=0.5,\ Q=1,\ \tau=0.1,\ H=1.75,\ R=0.2$",
                 fontsize=10, color="#536170")
        fig.text(0.055, 0.077,
                 "Risk is a discounted source observable, not default probability. "
                 "Call is normalized by its value at the fixed upper wall.",
                 fontsize=9, color="#344556")
        fig.text(0.055, 0.035,
                 "Fixed positive cost range: 0.01–3.0; marked field costs: 0.05, 0.2, 0.8. "
                 "These are stationary scalar calculations, with no training data or benchmark results.",
                 fontsize=8.6, color="#536170")
        title = "Fixed upper-wall cost-boundary operators: scalar stationary reference"
        png = DIRECTORY / "fixed_upper_stationary_operators.png"
        svg = DIRECTORY / "fixed_upper_stationary_operators.svg"
        fig.savefig(png, dpi=DPI, facecolor="white", metadata={"Description": title})
        fig.savefig(svg, facecolor="white", metadata={"Date": None, "Title": title})
        svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
        plt.close(fig)

    if sha256(SOURCE) != source_hash:
        raise RuntimeError("reference source changed during figure generation")
    manifest = {
        "schema_version": 1, "research_date": "2026-12-22",
        "scope": "scalar stationary reference; no training or performance experiment",
        "risk_semantics": "discounted source observable, not default probability",
        "inputs": [{"path": str(path.relative_to(REPOSITORY)), "sha256": sha256(path)}
                   for path in (SOURCE, Path(__file__).resolve())],
        "physical_parameters": asdict(model),
        "sampling": {
            "choice_rule": "fixed declared constants, without parameter selection",
            "positive_cost_range": COST_RANGE, "cost_grid": "geometric", "cost_points": COST_POINTS,
            "field_costs": FIELD_COSTS, "field_boundaries": [s.boundary for s in selected],
            "physical_x_range": [PHYSICAL_X_MIN, model.upper], "field_points": FIELD_POINTS,
            "difference_points": DIFFERENCE_POINTS, "difference_scheme": "centered on separately solved boundaries",
            "difference_relative_step": DIFFERENCE_RELATIVE_STEP,
        },
        "figure_sampling_diagnostic": {"maximum_derivative_relative_discrepancy": relative_discrepancy},
        "inverse_backend": "public FixedUpperModel.solve_cost with unchanged physical-cost acceptance checks",
        "render": {"size_inches": FIGURE_SIZE, "png_dpi": DPI},
        "software": {"python": platform.python_version(), "matplotlib": matplotlib.__version__,
                     "numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mpmath.__version__},
        "outputs": [{"path": str(path.relative_to(REPOSITORY)), "bytes": path.stat().st_size,
                     "sha256": sha256(path)} for path in (png, svg)],
    }
    destination = DIRECTORY / "FIGURE_MANIFEST.json"
    destination.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"manifest": str(destination), "outputs": manifest["outputs"],
                      "diagnostic": manifest["figure_sampling_diagnostic"]}, indent=2))


if __name__ == "__main__":
    main()
