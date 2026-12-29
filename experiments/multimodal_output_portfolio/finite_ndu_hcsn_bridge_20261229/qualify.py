"""Retained numerical qualification of the finite HCSN/NDU bridge."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import scipy

from .finite_control import Profile, solve, best_blind, evaluate_policy
from .independent_checks import independent_roots, projection_checks, utility_checks, full_tree_check


def control_checks(output):
    rows = []; solved = {}; arrays = {}
    for units in (2, 3, 4, 6, 8, 12, 24):
        p = Profile(units=units); result = solve(p); solved[units] = result
        replay = evaluate_policy(p, result["early_counts"], result["late_final_counts"])
        assert abs(replay["value"]-result["value"]) < 5e-12
        row = {"profile": asdict(p), "value": result["value"], "early_counts": result["early_counts"].tolist(),
               "late_final_counts": result["late_final_counts"].tolist(), "diagnostics": result["diagnostics"],
               "wait_value": float(result["root_values"][0]), "gain_over_wait": result["value"]-float(result["root_values"][0]),
               "fixed_policy_replay_error": abs(replay["value"]-result["value"])}
        if units in (2, 4, 8, 12):
            blind = best_blind(p, result); row["best_blind"] = blind
            fixed = evaluate_policy(p, blind["early_counts"], np.tile(blind["final_counts"], (4, 1)))
            assert abs(fixed["value"]-blind["value"]) < 5e-12 and result["value"] >= blind["value"]-5e-12
        rows.append(row)
        for key in ("root_values", "root_z", "early_counts", "late_final_counts"):
            arrays[f"{key}_{units}"] = result[key]
    assert all(solved[b]["value"] >= solved[a]["value"]-5e-12 for a, b in ((3, 6), (6, 12), (12, 24)))
    assert rows[5]["gain_over_wait"] > 1e-5 and rows[6]["gain_over_wait"] > 1e-3
    primary = solved[12]; arrays.update(states_12=primary["states"], late_values_12=primary["late_values"],
        late_final_indices_12=primary["late_final_indices"], root_remainder_12=primary["root_remainder"])
    ablations = []
    for p in (replace(Profile(), noise_profile="deadline"), replace(Profile(), risk_weight=0.0)):
        result = solve(p); evaluated = evaluate_policy(Profile(), result["early_counts"], result["late_final_counts"])
        gap = primary["value"]-evaluated["value"]
        assert gap >= -5e-12
        ablations.append({"profile": asdict(p), "own_objective_value": result["value"],
            "early_counts": result["early_counts"].tolist(), "value_under_primary_objective": evaluated["value"],
            "primary_policy_advantage": gap, "diagnostics": result["diagnostics"]})
    exploratory = []
    for cost in (0.0, .02, .05, .15):
        for delta in (.2, .35, .6, .8):
            p = Profile(service_cost=cost, deadline_probability=delta); result = solve(p)
            exploratory.append({"profile": asdict(p), "value": result["value"],
                "early_counts": result["early_counts"].tolist(),
                "gain_over_wait": result["value"]-float(result["root_values"][0])})
    np.savez_compressed(output/"FINITE_CONTROL.npz", **arrays)
    return {"grids": rows, "nested_grid_values_monotone": True, "ablations": ablations,
            "exploratory_cost_deadline_scan": exploratory,
            "primary_profile_kept_from_first_pilot": True,
            "coarse_wait_optimal_cases_retained": [r["profile"]["units"] for r in rows if abs(r["gain_over_wait"]) < 1e-12]}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent
    names = ("__init__.py", "finite_control.py", "independent_checks.py", "qualify.py", "THEORY_ZH.md")
    report = {"schema": "hepta.finite-ndu-hcsn-numerics.v1", "all_passed": False,
        "source_sha256": {n: hashlib.sha256((source/n).read_bytes()).hexdigest() for n in names},
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "torch_flow_executed_in_this_run": False, "profile": asdict(Profile())}
    started = time.perf_counter()
    try:
        for name, function in (("independent_roots", independent_roots), ("projection", projection_checks), ("utility", utility_checks)):
            report[name] = function(); print(json.dumps({"completed": name}), flush=True)
        report["independent_trees"] = [full_tree_check(Profile(units=k)) for k in (2, 3, 4)]
        report["independent_trees"].append(full_tree_check(Profile(units=3, noise_profile="deadline")))
        report["control"] = control_checks(args.output_dir)
        report["all_passed"] = True
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        (args.output_dir/"QUALIFICATION.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"all_passed": True, "elapsed_seconds": report["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
