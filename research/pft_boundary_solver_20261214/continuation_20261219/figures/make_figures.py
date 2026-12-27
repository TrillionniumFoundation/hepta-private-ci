"""Reproduce two evidence figures from frozen observed JSON; no experiments."""

import argparse
import hashlib
import json
from pathlib import Path
import platform

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

PINS = {
    "cache": "d9973491917be4c25519be0db87f7565db82ec373d47eaf7153183e5ee638a57",
    "field": "88c43722d577f8601a303f3629d65db7a6cb757491f802ea2b65c593af6c7ca6",
}
COLORS = ["#667085", "#7655A7", "#C88821", "#007F85"]
FIELD_COLORS = ["#236AB9", "#D98418", "#18856B"]
BACKGROUND = "#FFFFFF"
INK = "#243344"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_input(path, role):
    path = Path(path).resolve(strict=True)
    actual = digest(path)
    if actual != PINS[role]:
        raise ValueError(f"{role} source SHA256 mismatch: {actual}")
    return json.loads(path.read_text()), {
        "path": str(path), "sha256": actual, "bytes": path.stat().st_size}


def style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10.5,
        "axes.labelsize": 11, "axes.titlesize": 12.5,
        "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": "#A4ABB5",
        "xtick.color": INK, "ytick.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.facecolor": BACKGROUND, "figure.facecolor": BACKGROUND,
        "grid.color": "#E6E9EE", "grid.linewidth": 0.8,
        "svg.fonttype": "none", "svg.hashsalt": "pft-evidence-20261219",
        "savefig.dpi": 300,
    })


def finish(fig, out, stem, title):
    paths = []
    for extension in ("png", "svg"):
        path = out / f"{stem}.{extension}"
        metadata = {"Title": title, "Description": "Frozen JSON observations and explicitly stated analytic formulas."}
        if extension == "svg":
            metadata["Date"] = None
        fig.savefig(path, facecolor=BACKGROUND, metadata=metadata)
        paths.append({"filename": path.name, "sha256": digest(path), "bytes": path.stat().st_size})
    plt.close(fig)
    return paths


def cache_figure(data, out):
    if not data["complete"] or data["model_forward_performed"] or data["fresh_holdout_claim"]:
        raise ValueError("Unexpected cached-evidence scope")
    newton = data["proposals"]["N_rho1e-06_beta16"]
    q = data["proposals"]["Q_parent_gradient"]
    rows = [newton["arms"]["alpha0"], newton["arms"]["alpha1"],
            q["arms"]["alpha1"], q["arms"]["constrained"]]
    labels = ["Parent", "Fixed Newton", "Q raw", "Q ray"]
    if rows[0] != q["arms"]["alpha0"]:
        raise ValueError("The two parent records disagree")
    if not all(row["inside_numeric_preservation_interval"] for row in rows):
        raise ValueError("Expected registered points to be inside the preservation interval")
    if not all(p["calibration_was_previously_exposed"] for p in (newton, q)):
        raise ValueError("Calibration exposure mismatch")
    if newton["gap_reference"]["parameter_shape"] != [128, 846]:
        raise ValueError("Unexpected writable parameter space")
    values = np.array([row["regularized_ce"] for row in rows])
    gaps = np.array([row["unconstrained_writable_head_gap"]["gap_upper_diagnostic"] for row in rows])
    if not np.isfinite(values).all() or not np.all(np.isfinite(gaps) & (gaps > 0)):
        raise ValueError("Invalid observed objective/gap values")
    ray = next(part for part in q["partitions"] if part["owners"] == 1)
    fig = plt.figure(figsize=(14.4, 7.6))
    grid = fig.add_gridspec(2, 2, left=0.105, right=0.965, bottom=0.22, top=0.80,
                           width_ratios=[1.12, 1], height_ratios=[1.15, 0.8], hspace=0.66, wspace=0.37)
    full, zoom, bound = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[:, 1])
    for index, value in enumerate(values):
        full.scatter(value, index, s=85, color=COLORS[index], edgecolors="white", linewidth=0.7, zorder=3)
        full.annotate(f"{value:.12f}", (value, index), xytext=((-9, 0) if index == 0 else (9, 0)),
                      textcoords="offset points", ha=("right" if index == 0 else "left"), va="center", fontsize=10)
    full.set(yticks=range(4), yticklabels=labels, ylim=(3.55, -0.55),
             xlim=(values.min() - 0.0003, values.max() + 0.0003), xlabel="Regularized objective F(E)")
    full.ticklabel_format(axis="x", useOffset=False)
    full.set_xticks([4.497, 4.499, 4.501])
    full.set_title("A  |  Observed regularized objective", loc="left", pad=13, fontweight="bold")
    full.grid(axis="x")
    excess = (values[1:] - values[1]) * 1e7
    for index, value in enumerate(excess):
        zoom.scatter(value, index, s=70, color=COLORS[index + 1], edgecolors="white", linewidth=0.6, zorder=3)
        zoom.annotate(f"{value:.5f}", (value, index), xytext=(9, 0),
                      textcoords="offset points", va="center", fontsize=9.5)
    zoom.set(yticks=range(3), yticklabels=labels[1:], ylim=(2.5, -0.5), xlim=(-0.25, 5.0),
             xlabel=r"F(E) − F(fixed Newton)  [$10^{-7}$]")
    zoom.set_title("Magnified differences between the three updates", loc="left", fontsize=10.5, pad=8)
    zoom.grid(axis="x")
    zoom.axvline(0, color="#C2C8D1", linewidth=0.8)
    bound.set_xscale("log")
    for index, value in enumerate(gaps):
        bound.scatter(value, index, s=105, color=COLORS[index], edgecolors="white", linewidth=0.8, zorder=3)
        bound.annotate(f"{value:.4e}", (value, index), xytext=((-9, 0) if index == 0 else (9, 0)),
                       textcoords="offset points", ha=("right" if index == 0 else "left"), va="center", fontsize=10)
    bound.set(yticks=range(4), yticklabels=labels, ylim=(3.65, -0.65), xlim=(2e-19, 4e-2),
              xlabel="Full writable-head gap upper diagnostic")
    bound.set_xticks([1e-18, 1e-14, 1e-10, 1e-6, 1e-2])
    bound.set_title("B  |  Matrix gap over all writable coordinates", loc="left", pad=13, fontweight="bold")
    bound.grid(axis="x", which="major")
    fig.text(0.055, 0.947, "Observed CE cache: objective and full writable-head optimality", fontsize=19, fontweight="bold")
    fig.text(0.055, 0.898, "2,048 train rows  ·  128 × 846 writable coordinates  ·  50,304-class softmax  ·  ideal F64 updates", fontsize=11.2)
    fig.text(0.105, 0.119,
             f"Q-ray α = {rows[3]['alpha']:.12f}   |   1D ray gap = {ray['gap_upper_diagnostic']:.4e}   |   full writable gap = {gaps[3]:.4e}",
             fontsize=11, bbox={"boxstyle": "round,pad=0.55", "facecolor": "#EEF6F6", "edgecolor": "none"})
    fig.text(0.055, 0.072, "Observed points only; no interpolated α curve. Matrix gaps use zero constraint multipliers and do not enclose roundoff.", fontsize=9.3)
    fig.text(0.055, 0.043,
             f"Cached-feature diagnostics; no model forward; calibration already exposed. Full cache run: {data['cost']['wall_seconds']:.2f} s wall / {data['cost']['cpu_seconds']:.2f} s CPU.",
             fontsize=9.3)
    files = finish(fig, out, "ce_cache_objective_and_writable_gap", "Observed CE cache evidence")
    records = [{"name": label, "alpha": row["alpha"], "regularized_objective": float(value),
                "full_writable_gap_upper_diagnostic": float(gap),
                "source_arm": source} for label, row, value, gap, source in
               zip(labels, rows, values, gaps,
                   ["N_rho1e-06_beta16/alpha0", "N_rho1e-06_beta16/alpha1",
                    "Q_parent_gradient/alpha1", "Q_parent_gradient/constrained"])]
    return {"files": files, "observed_records": records,
            "q_ray_gap_separately_labeled": ray["gap_upper_diagnostic"],
            "objective_reference": "fixed Newton observed point, used only for displayed magnification",
            "prior_Newton_training_and_original_cache_acquisition_included_in_cost": False}


def field_figure(data, out):
    if data["status"] != "ok":
        raise ValueError("Field validation did not finish successfully")
    fig = plt.figure(figsize=(17.2, 8.0))
    grid = fig.add_gridspec(1, 3, left=0.055, right=0.975, bottom=0.29, top=0.78,
                           width_ratios=[1.0, 1.03, 1.13], wspace=0.36)
    fiber, terminal, contraction = [fig.add_subplot(grid[0, i]) for i in range(3)]
    b = np.linspace(-1.14, 1.14, 501)
    fiber.plot(1 - b * b, b, color=INK, linewidth=2.2, label=r"Analytic fiber: $a+b^2=1$", zorder=2)
    observed = np.array([item["parameters"] for item in data["observation_fibers"]])
    fiber.scatter(observed[:, 0], observed[:, 1], s=38, facecolors="white", edgecolors=INK, zorder=4, label="Recorded exact-output examples")
    angle = np.linspace(0, 2 * np.pi, 401)
    metric_handles = []
    for item, color, marker in zip(data["metric_selection"], FIELD_COLORS, ["D", "s", "^"]):
        qa, qb = item["metric_diagonal"]
        energy = item["minimum_energy"]
        points = np.array(item["optimal_parameters"])
        np.testing.assert_allclose(points[:, 0] + points[:, 1] ** 2, 1, atol=2e-15)
        np.testing.assert_allclose(0.5 * (qa * points[:, 0] ** 2 + qb * points[:, 1] ** 2), energy, atol=2e-15)
        fiber.plot(np.sqrt(2 * energy / qa) * np.cos(angle),
                   np.sqrt(2 * energy / qb) * np.sin(angle), color=color, linewidth=1.2, linestyle="--", alpha=0.75)
        fiber.scatter(points[:, 0], points[:, 1], s=88, marker=marker, color=color, edgecolors="white", linewidth=0.7, zorder=5)
        metric_handles.append(Line2D([], [], color=color, marker=marker, linestyle="--",
                              label=f"Q = diag({qa:g}, {qb:g}); min energy = {energy:g}"))
    fiber.set(xlabel="Parameter a", ylabel="Parameter b", xlim=(-1.08, 1.18), ylim=(-1.2, 1.2))
    fiber.set_aspect("equal", adjustable="box")
    fiber.grid(alpha=0.75)
    fiber.set_title("A  |  Output fiber and Q-metric selection", loc="left", pad=16, fontweight="bold", fontsize=12)
    handles, labels = fiber.get_legend_handles_labels()
    fiber.legend(handles + metric_handles, labels + [h.get_label() for h in metric_handles],
                 loc="upper center", bbox_to_anchor=(0.52, -0.16), fontsize=8.4, frameon=False, handlelength=2.0)
    records = data["terminal_conditions"]["penalty_sequence"]
    penalty = np.array([item["penalty"] for item in records])
    residual = np.array([item["output_residual"] for item in records])
    multiplier = np.array([item["penalty_times_residual"] for item in records])
    costate_b = np.array([item["terminal_costate"][1] for item in records])
    hard = data["terminal_conditions"]
    terminal.set_xscale("log", base=2)
    terminal.plot(penalty, residual, "o-", color=FIELD_COLORS[0], label=r"Output residual $r_\rho$", linewidth=1.6, markersize=5)
    terminal.plot(penalty, multiplier, "s-", color=FIELD_COLORS[1], label=r"Scaled residual $\rho r_\rho$", linewidth=1.6, markersize=5)
    terminal.plot(penalty, costate_b, "^-", color=FIELD_COLORS[2], label=r"Terminal costate $p_{T,b}$", linewidth=1.6, markersize=5)
    terminal.axhline(0, color="#A4ABB5", linewidth=0.9)
    terminal.axhline(hard["hard_terminal_costate"][1], color=FIELD_COLORS[2], linestyle=":", linewidth=1.3)
    terminal.text(2.05, -0.77, r"Hard limit: $\lambda=-1/2,\ p_{T,b}=-1/\sqrt{2}$", fontsize=9.3)
    terminal.text(2.05, -0.41, r"$r_\rho\to0$ while $\rho r_\rho=-1/2$", fontsize=10.8)
    terminal.set(xticks=penalty, xticklabels=[f"{value:g}" for value in penalty],
                 xlim=(1.7, 80), ylim=(-0.80, 0.065), xlabel=r"Penalty coefficient $\rho$",
                 ylabel="Signed terminal quantity")
    terminal.grid(axis="x", alpha=0.8)
    terminal.set_title("B  |  Soft penalty and hard terminal limit", loc="left", pad=16, fontweight="bold", fontsize=12)
    terminal.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), fontsize=9, frameon=False)
    case_labels = ["Exact J", "Bounded J error", r"Constraint $\Delta a=0$"]
    case_handles = []
    for case, label, color, marker in zip(data["local_inverse_cases"], case_labels, FIELD_COLORS, ["o", "s", "^"]):
        steps = case["iterations"]
        k = [step["iteration"] for step in steps]
        error = np.array([step["actual_parameter_error"] for step in steps])
        upper = np.array([step["posterior_parameter_error_bound"] for step in steps])
        if not np.all((error > 0) & (upper >= error)):
            raise ValueError("Invalid local inverse trajectory")
        contraction.plot(k, upper, "--", color=color, linewidth=1.1, alpha=0.8)
        contraction.plot(k, error, marker=marker, color=color, linewidth=1.6, markersize=4)
        case_handles.append(Line2D([], [], color=color, marker=marker, linewidth=1.6,
                            label=label + f"; q ≤ {case['contraction_bound']:.3f}"))
    contraction.set_yscale("log")
    contraction.set(xlabel="Recorded iteration k", ylabel="Parameter error / a posteriori bound",
                    xlim=(-0.4, 14.6), ylim=(1e-16, 1e-2), xticks=[0, 3, 6, 9, 12, 14])
    contraction.set_yticks([1e-3, 1e-6, 1e-9, 1e-12, 1e-15])
    contraction.grid(alpha=0.8)
    contraction.set_title("C  |  Recorded local contraction", loc="left", pad=16, fontweight="bold", fontsize=12)
    contraction.legend(handles=case_handles, loc="upper center", bbox_to_anchor=(0.5, -0.16), fontsize=9, frameon=False)
    contraction.text(0.96, 0.95, "Solid + markers: actual error\nDashed: recorded posterior bound",
                     transform=contraction.transAxes, fontsize=8.9, va="top", ha="right",
                     bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.93})
    fig.text(0.055, 0.943, r"Synthetic nonlinear boundary: $f(a,b;x)=ax+b^2x^2$", fontsize=20, fontweight="bold")
    fig.text(0.055, 0.891, "One observed output does not identify parameters; a chosen metric and a local inverse section add different information.", fontsize=11.3)
    fig.text(0.055, 0.068, "A: analytic fiber and energy ellipses; marked solutions are recorded. B: four recorded penalty points; dotted line is the hard-limit formula.", fontsize=9.5)
    fig.text(0.055, 0.039, "C: recorded finite-polynomial trajectories only; joining segments are visual guides. No LLM, training-speed or new-holdout result.", fontsize=9.5)
    files = finish(fig, out, "nonlinear_boundary_metric_and_contraction", "Synthetic nonlinear boundary validation")
    return {"files": files, "data_scope": data["numerical_semantics"],
            "analytic_formulas": {
                "observation_fiber": "x=1, y=1: a=1-b^2",
                "metric_energy_contour": "qa*a^2+qb*b^2=2*recorded_minimum_energy",
                "soft_penalty_reference": "r_rho=-1/(2*rho), rho*r_rho=-1/2",
                "hard_limit": "lambda=-1/2, p_T=(-1/2,-1/sqrt(2))",
                "local_example_context": "theta0=(0,1/2), x=1, target output increment=1/16; from verify_nonlinear_boundary.py"},
            "recorded_case_iteration_counts": {case["name"]: len(case["iterations"]) for case in data["local_inverse_cases"]},
            "new_experiment_performed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--field", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    cache, cache_identity = load_input(args.cache, "cache")
    field, field_identity = load_input(args.field, "field")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    names = ["ce_cache_objective_and_writable_gap", "nonlinear_boundary_metric_and_contraction"]
    if any((out / (stem + suffix)).exists() for stem in names for suffix in [".png", ".svg"]):
        raise FileExistsError("Figure outputs already exist; choose an empty output directory")
    if (out / "FIGURE_MANIFEST.json").exists():
        raise FileExistsError("Figure manifest already exists")
    style()
    report = {"schema": "pft.evidence-figures.v1", "inputs": {"cache": cache_identity, "field": field_identity},
              "renderer_source_sha256": digest(__file__),
              "environment": {"python": platform.python_version(), "numpy": np.__version__, "matplotlib": matplotlib.__version__},
              "figures": {"real_cache": cache_figure(cache, out), "synthetic_field": field_figure(field, out)}}
    (out / "FIGURE_MANIFEST.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"out": str(out), "figures": 2, "exports": 4, "manifest_sha256": digest(out / "FIGURE_MANIFEST.json")}))


if __name__ == "__main__":
    main()

