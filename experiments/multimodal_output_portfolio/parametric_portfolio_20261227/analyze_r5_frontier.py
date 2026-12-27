"""Post-study analytic frontier from the complete, unchanged R5 coefficients."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import parametric_frontier as pf


COEFFICIENT_SHA = "598720cedb2564b9c6a77a7b3e115d8d7b339b7c028cd76fef382c4020b6dd9c"


def main(args):
    if hashlib.sha256(args.coefficients.read_bytes()).hexdigest() != COEFFICIENT_SHA:
        raise ValueError("Only the complete, unchanged R5 coefficients are accepted")
    coefficients = json.loads(args.coefficients.read_text())["coefficients"]
    result = {"schema": "hepta.ndu.r5-post-study-all-budget-analysis.v1",
              "coefficient_sha256": COEFFICIENT_SHA,
              "new_candidates_or_budget_experiments": False,
              "registered156_solutions_or21_family_modified": False,
              "scope": "Analytical consequences for original1078 training rows and nine fixed R3 candidates; not a new evaluation",
              "pools": {}}
    pools = {"pooled_nine": sorted(coefficients)}
    pools.update({"seed_" + seed: sorted(n for n in coefficients if n.startswith(seed + "/"))
                  for seed in ("1103", "2207", "3301")})
    for pool, names in pools.items():
        values = [pf.unpacked(coefficients[n]["moment"]) for n in names]
        costs = [pf.unpacked(coefficients[n]["expected_compute"]) for n in names]
        hull = pf.build_frontier(names, values, costs)
        if len(hull["segments"]):
            segment = hull["segments"][0]
            lower, upper = pf.unpacked(segment["left_budget"]), pf.unpacked(segment["right_budget"])
            segment["midpoint_analytic_weights"] = pf.evaluate(hull, (lower + upper) / 2)
            segment["width_macs_float"] = float(upper - lower)
            left, right = hull["knots"][:2]
            segment["endpoint_ce_gain_float"] = math.log(float(pf.unpacked(left["moment"]) / pf.unpacked(right["moment"]))) / 2
        result["pools"][pool] = hull
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "ALL_BUDGET_FRONTIERS.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    colors = {"1103": "#B55A16", "2207": "#1B7890", "3301": "#6651A6"}
    markers = {"initial_soft": "s", "joint_expected_net": "o", "joint_moment": "D"}
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4), layout="constrained")
    for name, coefficient in coefficients.items():
        seed, method = name.split("/")
        cost, moment = float(pf.unpacked(coefficient["expected_compute"])), float(pf.unpacked(coefficient["moment"]))
        axes[0].scatter(cost, -math.log(moment) / 2, color=colors[seed], marker=markers[method], s=55,
                        label=seed + " / " + method.replace("joint_", ""))
    pooled = result["pools"]["pooled_nine"]["knots"][0]
    c0, ce0 = float(pf.unpacked(pooled["cost"])), -math.log(float(pf.unpacked(pooled["moment"]))) / 2
    axes[0].plot([c0, 10000], [ce0, ce0], color="#333333", lw=1.5, ls="--", label="pooled all-budget optimum")
    axes[0].set(xlabel="Expected dense MACs on fixed original inputs", ylabel="Root certainty equivalent",
                title="Nine frozen candidates")
    axes[0].legend(fontsize=7, loc="lower left", ncols=2)
    frontier = result["pools"]["seed_1103"]
    knots = frontier["knots"]
    left, right = [float(pf.unpacked(k["cost"])) for k in knots]
    ml, mr = [float(pf.unpacked(k["moment"])) for k in knots]
    budgets = np.linspace(left, right, 200)
    weights = (budgets - left) / (right - left)
    ce = -.5 * np.log((1 - weights) * ml + weights * mr)
    axes[1].plot(budgets, ce, color=colors["1103"], lw=2, label="analytic two-policy frontier")
    axes[1].plot([right, 7250], [-math.log(mr) / 2] * 2, color=colors["1103"], lw=2)
    axes[1].scatter([7250], [-math.log(mr) / 2], s=50, color="#111111", label="registered feasible grid point")
    axes[1].axvline(7000, color="#999999", ls=":", lw=1)
    axes[1].annotate("7000: infeasible", xy=(7000, ce[0]), xytext=(7045, ce[0] + .000035),
                     arrowprops={"arrowstyle": "-", "color": "#777777"}, fontsize=8)
    axes[1].axvspan(left, right, color=colors["1103"], alpha=.09)
    axes[1].annotate("31.568 MAC mixing interval", xy=((left + right) / 2, ce[len(ce) // 2]),
                     xytext=(7060, ce[0] + .00014), arrowprops={"arrowstyle": "-", "color": "#555555"}, fontsize=8)
    axes[1].set(xlabel="Expected-MAC budget", ylabel="Root certainty equivalent",
                title="Seed 1103: interval missed by the fixed grid", xlim=(6990, 7270))
    axes[1].legend(fontsize=8, loc="lower right")
    axes[1].ticklabel_format(style="plain", useOffset=False, axis="y")
    fig.suptitle("R5 follow-up analysis: original 1,078 training inputs; no new generation or evaluation", fontsize=11)
    for extension in ("png", "pdf", "svg"):
        fig.savefig(args.output / ("R5_All_Budget_Frontier." + extension), dpi=180)
    plt.close(fig)
    print(json.dumps({"pools": len(result["pools"]), "mixed_intervals": sum(len(p["segments"]) for p in result["pools"].values()),
                      "coefficient_sha256": COEFFICIENT_SHA}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coefficients", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
