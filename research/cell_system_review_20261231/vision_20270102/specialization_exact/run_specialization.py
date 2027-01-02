#!/usr/bin/env python3
"""Exact finite specialization model, with explicitly assumed payoffs and costs.

No training or agent evaluation is performed. Fractions determine every result;
floating-point conversion is confined to SVG rendering. Run from any directory:
    python3 run_specialization.py
"""

import csv
import hashlib
import itertools
import json
from fractions import Fraction
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
F = Fraction


def evaluate(settings, scenario, p, e0, e1, dispatch, horizon):
    """Integrate the declared two-context decision model exactly."""
    table = settings["scenarios"][scenario]
    operators = {name: tuple(map(F, values)) for name, values in table.items()}
    probabilities, errors = (p, 1 - p), (e0, e1)
    if horizon <= 0 or any(not 0 <= x <= 1 for x in probabilities + errors):
        raise ValueError("Invalid horizon, context probability or routing error")
    base_cost = F(settings["base_operating_cost"])
    fixed_cost = sum(map(F, settings["fixed_operator_costs"].values()))
    split_cost = sum(map(F, settings["specialized_costs"].values()))
    efficient_cost = sum(map(F, settings["efficient_contextual_costs"].values()))
    efficient_dispatch = dispatch * F(settings["efficient_contextual_dispatch_multiplier"])
    if base_cost + dispatch > F(settings["per_task_operating_cost_cap"]):
        raise ValueError("Specialized execution exceeds the declared budget cap")
    if max(fixed_cost, split_cost, efficient_cost) > F(settings["one_time_cost_cap"]):
        raise ValueError("Setup exceeds the declared common budget cap")

    fixed_rewards = {
        name: sum(prob * reward for prob, reward in zip(probabilities, values))
        for name, values in operators.items()
    }
    best_fixed = max(fixed_rewards, key=fixed_rewards.get)
    oracle = F(0)
    routed = F(0)
    noise_loss = F(0)
    for context, (prob, error) in enumerate(zip(probabilities, errors)):
        best = max(operators, key=lambda name: operators[name][context])
        alternative = next(name for name in operators if name != best)
        good, bad = operators[best][context], operators[alternative][context]
        oracle += prob * good
        routed += prob * ((1 - error) * good + error * bad)
        noise_loss += prob * error * (good - bad)

    weak_reward = sum(prob * F(reward) for prob, reward in zip(
        probabilities, settings["weak_generic_reward"]
    ))
    fixed_utility = fixed_rewards[best_fixed] - base_cost - fixed_cost / horizon
    weak_utility = weak_reward - base_cost - fixed_cost / horizon
    split_utility = routed - base_cost - dispatch - split_cost / horizon
    matched_utility = routed - base_cost - dispatch - split_cost / horizon
    efficient_utility = routed - base_cost - efficient_dispatch - efficient_cost / horizon
    complementarity = oracle - fixed_rewards[best_fixed]
    additional_setup = (split_cost - fixed_cost) / horizon
    closed_form_gain = complementarity - noise_loss - dispatch - additional_setup
    observed_gain = split_utility - fixed_utility
    if observed_gain != closed_form_gain:
        raise ArithmeticError("Direct integration disagrees with specialization identity")

    a = operators["A"][0] - operators["B"][0]
    b = operators["B"][1] - operators["A"][1]
    two_complementary_identity = a > 0 and b > 0
    if two_complementary_identity:
        value = min(p * a, (1 - p) * b) - p * e0 * a - (1 - p) * e1 * b
        if value - dispatch - additional_setup != observed_gain:
            raise ArithmeticError("Two-specialist formula disagrees with integration")
    operating_margin = complementarity - noise_loss - dispatch
    minimum_horizon = None
    if operating_margin > 0:
        threshold = (split_cost - fixed_cost) / operating_margin
        minimum_horizon = max(1, threshold.numerator // threshold.denominator + 1)
    return {
        "scenario": scenario, "p_context_0": p, "routing_error_0": e0,
        "routing_error_1": e1, "dispatch_cost": dispatch, "horizon": horizon,
        "best_fixed_operator": best_fixed, "oracle_reward": oracle,
        "routed_reward": routed, "best_fixed_reward": fixed_rewards[best_fixed],
        "complementarity": complementarity, "routing_loss": noise_loss,
        "base_operating_cost": base_cost, "fixed_setup_cost": fixed_cost,
        "specialized_setup_cost": split_cost, "additional_setup_per_task": additional_setup,
        "specialized_utility": split_utility, "best_fixed_utility": fixed_utility,
        "weak_generic_utility": weak_utility, "matched_contextual_utility": matched_utility,
        "efficient_contextual_utility": efficient_utility,
        "gain_vs_weak_generic": split_utility - weak_utility,
        "gain_vs_best_fixed": observed_gain,
        "gain_vs_matched_contextual": split_utility - matched_utility,
        "gain_vs_efficient_contextual": split_utility - efficient_utility,
        "gain_ignoring_additional_setup": operating_margin,
        "minimum_integer_horizon_for_positive_gain": minimum_horizon,
        "two_complementary_identity_checked": two_complementary_identity,
    }


def serializable(record):
    return {key: str(value) if isinstance(value, F) else value for key, value in record.items()}


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(map(serializable, rows))


def plot_phase(settings, phase, output):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import TwoSlopeNorm
        import numpy as np
    except ImportError as error:
        return {"status": "unavailable", "reason": str(error)}
    matplotlib.rcParams.update({"svg.hashsalt": settings["experiment_id"], "font.size": 10})
    errors = sorted({row["routing_error"] for row in phase})
    horizons = sorted({row["horizon"] for row in phase})
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.0), sharey=True)
    norm = TwoSlopeNorm(vmin=-0.25, vcenter=0, vmax=0.25)
    for axis, name, title in zip(axes, ("complementary", "redundant"),
                                 ("Complementary specialists", "Redundant specialists")):
        values = np.array([[float(row[name]) for row in phase if row["horizon"] == h]
                           for h in horizons])
        mesh = axis.pcolormesh(list(map(float, errors)), horizons, values,
                               cmap="RdBu", norm=norm, shading="nearest", rasterized=False)
        axis.set_yscale("log")
        axis.set_ylim(1, 1000)
        axis.set_xlim(0, 0.5)
        axis.set_xlabel("Symmetric routing error probability")
        axis.set_title(title)
        if name == "complementary":
            boundary = [(F(1, 5) - F(1, 50) - F(1, h)) / F(2, 5) for h in horizons]
            selected = [(float(e), h) for e, h in zip(boundary, horizons) if 0 <= e <= F(1, 2)]
            axis.plot([e for e, h in selected], [h for e, h in selected],
                      color="#222222", linestyle="--", linewidth=1.4, label="Exact zero-gain boundary")
            axis.legend(loc="lower right", fontsize=8)
        else:
            axis.text(0.25, 42, "No positive-gain region", ha="center", color="#222222",
                      bbox={"facecolor": "white", "alpha": 0.85, "edgecolor": "none"})
    axes[0].set_ylabel("Number of future tasks H (log scale)")
    fig.suptitle("Exact analytical toy: specialization gain after all declared costs", fontsize=13)
    fig.subplots_adjust(left=0.075, right=0.87, bottom=0.20, top=0.84, wspace=0.14)
    color_axis = fig.add_axes((0.89, 0.23, 0.018, 0.58))
    fig.colorbar(mesh, cax=color_axis, extend="min", label="Net gain vs best fixed operator")
    fig.text(0.075, 0.09, "p = 1/2; dispatch = 1/50 per task; additional setup = 1. "
             "Values below -0.25 use the lowest color.", fontsize=9)
    fig.text(0.075, 0.045, "Assumed payoffs/costs; no model trained. "
             "Same-map, same-cost contextual monolith ties the specialized system exactly.", fontsize=9)
    fig.savefig(output, metadata={"Date": None, "Creator": "Exact rational specialization experiment"})
    plt.close(fig)
    return {"status": "created", "matplotlib_version": matplotlib.__version__, "file": output.name}


def main():
    settings_bytes = (ROOT / "settings.json").read_bytes()
    settings = json.loads(settings_bytes)
    grid = settings["grid"]
    rows = [evaluate(settings, scenario, F(p), F(e0), F(e1), F(d), horizon)
            for scenario, p, e0, e1, d, horizon in itertools.product(
                settings["scenarios"], grid["context_0_probability"],
                grid["context_0_routing_error"], grid["context_1_routing_error"],
                grid["dispatch_cost"], grid["horizons"])]
    write_csv(ROOT / "results.csv", rows)

    phase_settings = settings["phase_grid"]
    phase = []
    for horizon in phase_settings["horizons"]:
        for numerator in range(phase_settings["routing_error_numerator_start"],
                               phase_settings["routing_error_numerator_stop"] + 1):
            error = F(numerator, phase_settings["routing_error_denominator"])
            point = {"horizon": horizon, "routing_error": error}
            for scenario in phase_settings["scenarios"]:
                record = evaluate(settings, scenario, F(phase_settings["context_0_probability"]),
                                  error, error, F(phase_settings["dispatch_cost"]), horizon)
                point[scenario] = record["gain_vs_best_fixed"]
            phase.append(point)
    write_csv(ROOT / "phase_grid.csv", phase)
    plot_status = plot_phase(settings, phase, ROOT / "specialization_phase.svg")

    named_specs = {
        "complementary_long_horizon": ("complementary", "1/2", "1/10", "1/10", "1/50", 100),
        "complementary_short_horizon": ("complementary", "1/2", "1/10", "1/10", "1/50", 5),
        "complementary_high_noise": ("complementary", "1/2", "1/2", "1/2", "1/50", 100),
        "redundant_weak_baseline_trap": ("redundant", "1/2", "0", "0", "1/50", 10),
        "rare_context_asymmetric": ("asymmetric_complementary", "1/5", "1/10", "1/10", "1/50", 100),
        "exact_zero_gain_boundary": ("complementary", "1/2", "17/40", "17/40", "1/50", 100),
    }
    named = {name: serializable(evaluate(settings, scenario, F(p), F(e0), F(e1), F(d), horizon))
             for name, (scenario, p, e0, e1, d, horizon) in named_specs.items()}
    counts = {}
    for scenario in settings["scenarios"]:
        group = [r for r in rows if r["scenario"] == scenario]
        counts[scenario] = {"cases": len(group),
                            "positive_vs_best_fixed": sum(r["gain_vs_best_fixed"] > 0 for r in group),
                            "zero_vs_best_fixed": sum(r["gain_vs_best_fixed"] == 0 for r in group),
                            "negative_vs_best_fixed": sum(r["gain_vs_best_fixed"] < 0 for r in group)}
    checks = {
        "direct_integration_equals_general_identity": len(rows),
        "two_complementary_closed_form_checks": sum(r["two_complementary_identity_checked"] for r in rows),
        "same_map_same_cost_contextual_ties": sum(r["gain_vs_matched_contextual"] == 0 for r in rows),
        "efficient_contextual_dominates": sum(r["gain_vs_efficient_contextual"] < 0 for r in rows),
        "weak_baseline_positive_but_best_fixed_negative": sum(
            r["gain_vs_weak_generic"] > 0 and r["gain_vs_best_fixed"] < 0 for r in rows),
        "interpretation": "Algebraic model checks, not measured model capability or RSI evidence",
    }
    artifact_names = ["settings.json", "run_specialization.py", "results.csv", "phase_grid.csv"]
    if plot_status["status"] == "created":
        artifact_names.append("specialization_phase.svg")
    summary = {
        "experiment_id": settings["experiment_id"], "evidence_class": settings["evidence_class"],
        "settings_sha256": hashlib.sha256(settings_bytes).hexdigest(),
        "python_version": sys.version.split()[0], "arithmetic": "fractions.Fraction; no sampling",
        "case_count": len(rows), "phase_grid_points": len(phase),
        "scenario_counts": counts, "exact_checks": checks, "named_cases": named,
        "plot": plot_status, "interpretation_limits": settings["interpretation_limits"],
        "artifact_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                            for name in artifact_names},
    }
    (ROOT / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    print(json.dumps({"cases": len(rows), "phase_points": len(phase), "checks": checks,
                      "scenario_counts": counts, "plot": plot_status}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
