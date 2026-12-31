"""Independent finite-state CTMC control/absorption checks for the fixed protocol."""

import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy
from scipy.linalg import solve_banded
from scipy.optimize import minimize_scalar

SOURCE_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(SOURCE_ROOT))
from tools.hcsn.controlled_belief_20261231.model import BeliefPlan, Parameters


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ctmc_reference(raw, intervals):
    """Solve the CTMC Bellman equation, then its separate absorption systems.

    Does not use the candidate's threshold, value, h function, selected rate,
    or continuous expected-time formula. Rates minimize cost/jump intensity
    numerically, including both declared bounds.
    """
    p = np.linspace(0.0, 1.0, intervals + 1)
    reward = np.maximum(p, 1.0 - p)
    if raw["mu"] == 0:
        return {"grid": p, "value": reward, "success": reward,
                "time": np.zeros_like(p), "cost": np.zeros_like(p),
                "rate": 0.0, "lower": 0.5, "upper": 0.5,
                "iterations": 0, "bellman_residual": 0.0,
                "absorption_error": 0.0}

    def running_cost(u):
        return raw["eta"] + raw["c"] * u + raw["r"] * u * u / 2.0

    def per_information(u):
        return running_cost(u) / u if u > 0 else float("inf")

    lower, upper = raw["u_min"], raw["u_max"]
    candidates = [upper]
    if lower > 0:
        candidates.append(lower)
    if lower < upper:
        optimum = minimize_scalar(per_information, bounds=(lower, upper),
                                  method="bounded", options={"xatol": 1e-13})
        if not optimum.success:
            raise RuntimeError("reference rate minimization failed")
        candidates.append(float(optimum.x))
    rate = min(candidates, key=per_information)
    spacing = 1.0 / intervals
    variance = (2.0 * raw["mu"] / raw["sigma"]) ** 2 * rate * p ** 2 * (1.0 - p) ** 2
    jump_rate = variance / (2.0 * spacing ** 2)
    holding_time = np.zeros_like(p)
    holding_time[1:-1] = 1.0 / (2.0 * jump_rate[1:-1])
    step_cost = running_cost(rate) * holding_time
    wait = np.zeros(intervals + 1, dtype=bool)

    def matrix(mask):
        band = np.zeros((3, intervals + 1))
        band[1] = 1.0
        band[0, 1:] = -0.5 * mask[:-1]
        band[2, :-1] = -0.5 * mask[1:]
        return band

    for iteration in range(intervals + 5):
        band = matrix(wait)
        rhs = np.where(wait, -step_cost, reward)
        value = solve_banded((1, 1), band, rhs)
        wait_value = reward.copy()
        wait_value[1:-1] = 0.5 * (value[:-2] + value[2:]) - step_cost[1:-1]
        new_wait = wait_value > reward + 1e-13
        new_wait[[0, -1]] = False
        if np.array_equal(wait, new_wait):
            break
        wait = new_wait
    else:
        raise RuntimeError("reference policy iteration did not terminate")

    success = solve_banded((1, 1), band, np.where(wait, 0.0, reward))
    elapsed = solve_banded((1, 1), band, np.where(wait, holding_time, 0.0))
    probability = solve_banded((1, 1), band, np.where(wait, 0.0, 1.0))
    cost = running_cost(rate) * elapsed
    residual = float(np.max(np.abs(value - np.maximum(reward, wait_value))))
    if np.max(np.abs(value - success + cost)) > 1e-9:
        raise ArithmeticError("independent terminal reward and cost do not reproduce value")
    indices = np.flatnonzero(wait)
    if not len(indices):
        raise ArithmeticError("reference grid failed to resolve a nonzero continuation region")
    return {"grid": p, "value": value, "success": success, "time": elapsed,
            "cost": cost, "rate": rate, "lower": float(p[indices[0] - 1]),
            "upper": float(p[indices[-1] + 1]), "iterations": iteration + 1,
            "bellman_residual": residual,
            "absorption_error": float(np.max(np.abs(probability - 1.0)))}


def rejected_cases(base):
    overrides = [
        {"mu": -1}, {"sigma": 0}, {"eta": 0}, {"r": 0}, {"c": -1},
        {"u_min": -1}, {"u_max": 0}, {"u_min": 5}, {"mu": True},
        {"sigma": float("nan")}, {"eta": float("inf")},
        {"mu": 1e300, "sigma": 1e-300}, {"mu": 1e-300},
        {"mu": 1e6, "eta": 1e-15, "r": 1e-15, "c": 0},
    ]
    results = []
    for changes in overrides:
        try:
            BeliefPlan.solve(Parameters(**(base | changes)))
        except (ValueError, ArithmeticError, OverflowError) as exc:
            results.append({"input": {k: repr(v) for k, v in changes.items()},
                            "rejected": True, "reason": str(exc)})
        else:
            results.append({"input": {k: repr(v) for k, v in changes.items()}, "rejected": False})
    plan = BeliefPlan.solve(Parameters(**base))
    for prior in [-0.01, 1.01, True, float("nan"), float("inf")]:
        try:
            plan.evaluate(prior)
        except (ValueError, ArithmeticError) as exc:
            results.append({"prior": repr(prior), "rejected": True, "reason": str(exc)})
        else:
            results.append({"prior": repr(prior), "rejected": False})
    return results


def main():
    parser = argparse.ArgumentParser()
    folder = SOURCE_ROOT / "research/hcsn_fbsde_review_20261231"
    parser.add_argument("--protocol", type=Path, default=folder / "CONTROLLED_BELIEF_PROTOCOL.json")
    parser.add_argument("--output", type=Path, default=folder / "CONTROLLED_BELIEF_RESULTS.json")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Choose a fresh output name; previous execution evidence is retained")
    sources = [Path(__file__), Path(__file__).with_name("model.py"), args.protocol]
    before = {p.name: digest(p) for p in sources}
    protocol = json.loads(args.protocol.read_text())
    gates = protocol["gates"]
    started, cpu_started = time.perf_counter(), time.process_time()
    report = {"schema": protocol["schema"], "status": "running", "source_hashes_before": before,
              "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                          "scipy": scipy.__version__, "device": "local_cpu"}, "cases": []}
    arrays = {}
    passed = True
    try:
        for case in protocol["cases"]:
            raw = {k: v for k, v in case.items() if k != "name"}
            plan = BeliefPlan.solve(Parameters(**raw))
            row = {"name": case["name"], "parameters": raw,
                   "plan": {k: v for k, v in asdict(plan).items() if k != "parameters"},
                   "at_half": plan.evaluate(0.5), "grids": []}
            for count in protocol["grid_intervals"]:
                ref = ctmc_reference(raw, count)
                candidate = [plan.evaluate(float(p)) for p in ref["grid"]]
                values = np.array([v["value"] for v in candidate])
                times = np.array([v["expected_time"] for v in candidate])
                successes = np.array([v["success_probability"] for v in candidate])
                costs = np.array([v["expected_cost"] for v in candidate])
                metrics = {"intervals": count, "reference_iterations": ref["iterations"],
                           "value_max_error": float(np.max(np.abs(values - ref["value"]))),
                           "time_normalized_error": float(np.max(np.abs(times - ref["time"])) / max(1.0, float(np.max(times)))),
                           "success_max_error": float(np.max(np.abs(successes - ref["success"]))),
                           "cost_max_error": float(np.max(np.abs(costs - ref["cost"]))),
                           "boundary_grid_error": max(abs(plan.lower - ref["lower"]), abs(plan.upper - ref["upper"])) * count,
                           "rate_relative_error": abs(plan.rate - ref["rate"]) / max(1.0, plan.rate),
                           "bellman_value_residual": ref["bellman_residual"],
                           "absorption_probability_error": ref["absorption_error"]}
                row["grids"].append(metrics)
                arrays[f"{case['name']}_{count}"] = np.column_stack((ref["grid"], values, ref["value"], times, ref["time"], costs, ref["cost"]))
            finest = row["grids"][-1]
            checks = {
                "value": finest["value_max_error"] <= gates["finest_value_max_absolute_error"],
                "time": finest["time_normalized_error"] <= gates["finest_time_normalized_error"],
                "success": finest["success_max_error"] <= gates["finest_success_max_absolute_error"],
                "cost": finest["cost_max_error"] <= gates["finest_cost_max_absolute_error"],
                "boundary": finest["boundary_grid_error"] <= gates["boundary_grid_units"],
                "rate": finest["rate_relative_error"] <= gates["rate_relative_error"],
                "bellman": all(g["bellman_value_residual"] <= gates["bellman_value_residual"] for g in row["grids"]),
                "absorption": all(g["absorption_probability_error"] <= gates["absorption_probability_error"] for g in row["grids"]),
                "refinement": finest["value_max_error"] <= gates["finest_over_coarsest_value_error"] * row["grids"][0]["value_max_error"] + 1e-12,
                "endpoints": plan.evaluate(0.0)["value"] == plan.evaluate(1.0)["value"] == 1.0,
            }
            row["checks"] = checks
            row["passed"] = all(checks.values())
            passed &= row["passed"]
            report["cases"].append(row)
        base = {k: v for k, v in protocol["cases"][0].items() if k != "name"}
        report["rejections"] = rejected_cases(base)
        passed &= all(x["rejected"] for x in report["rejections"])
        best = BeliefPlan.solve(Parameters(**base)).evaluate(0.5)
        report["fixed_rate_comparisons"] = []
        for rate in [0.1, 0.5, 1.0, 2.0]:
            fixed = BeliefPlan.solve(Parameters(**(base | {"u_min": rate, "u_max": rate})))
            result = fixed.evaluate(0.5)
            report["fixed_rate_comparisons"].append({"rate": rate, "own_optimal_threshold": fixed.upper,
                                                      "at_half": result, "value_gap_to_optimum": best["value"] - result["value"]})
            passed &= result["value"] <= best["value"] + 1e-12
        report["status"] = "passed" if passed else "failed"
    except Exception as exc:
        report["status"] = "failed"
        report["exception"] = {"type": type(exc).__name__, "message": str(exc)}
        passed = False
    report["elapsed_seconds"] = time.perf_counter() - started
    report["cpu_seconds"] = time.process_time() - cpu_started
    report["source_hashes_after"] = {p.name: digest(p) for p in sources}
    if report["source_hashes_after"] != before:
        report["status"] = "failed_source_changed"
        passed = False
    report["counts"] = {"model_training": 0, "external_sensor_trajectories": 0,
                        "hia_executions": 0,
                        "ctmc_grid_solves": sum(len(x["grids"]) for x in report["cases"] if x["parameters"]["mu"] > 0),
                        "no_signal_grid_checks": sum(len(x["grids"]) for x in report["cases"] if x["parameters"]["mu"] == 0)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    array_path = args.output.with_suffix(".npz")
    np.savez_compressed(array_path, **arrays)
    report["arrays"] = {"filename": array_path.name, "sha256": digest(array_path),
                        "columns": ["prior", "candidate_value", "ctmc_value", "candidate_time", "ctmc_time", "candidate_cost", "ctmc_cost"]}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "cases": len(report["cases"]), "output": str(args.output),
                      "seconds": report["elapsed_seconds"]}, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
