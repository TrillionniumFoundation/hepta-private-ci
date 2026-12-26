#!/usr/bin/env python3
"""Two fixed mathematical controls for shared-head occupancy MILP.

This program does not read or execute a Hepta checkpoint or any experimental
world. Numerical MILP output is checked against exact rational enumeration;
it is never written as a model or promoted to a production candidate.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import platform
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output-v1"
COUNTS = {"mathematical_examples_started": 0, "mathematical_examples_completed": 0,
          "milp_calls_attempted": 0, "milp_calls_completed": 0,
          "exact_grid_points": 0, "real_model_forward": 0, "neural_backward": 0,
          "actual_checkpoint_reads": 0, "hepta_worlds_read": 0,
          "new_random_worlds": 0, "entropy": 0, "checkpoint_writes": 0,
          "production_admission": 0}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(name, value):
    with (OUT / name).open("xb") as stream:
        stream.write(encode(value))
        stream.flush()
        os.fsync(stream.fileno())


def fraction_text(value):
    return str(value.numerator) + "/" + str(value.denominator)


def policy_value(actions):
    # Exact immediate rewards; probability one half is paid only after READ.
    if actions[0] == 0:
        return F(1, 10)
    return -F(3, 10) + F(1, 2) * (
        (F(1) if actions[1] == 0 else -F(1))
        + (-F(1) if actions[2] == 0 else F(1))
    )


def exact_grid(case):
    features = [F(x) for x in case["features"]]
    margin = F(1, 20)
    baseline = [F(0), -F(1, 5)]
    policies = {}
    valid = 0
    # Every nonempty closed policy polygon has a vertex in this grid:
    # all RHS have denominator 20; 2x2 integer determinants are 1 or 2.
    # Absolute-edit kink planes have the same property.
    for wi in range(-20, 21):
        for bi in range(-28, 13):
            COUNTS['exact_grid_points'] += 1
            w, b = F(wi, 40), F(bi, 40)
            differences = [w * x + b for x in features]
            if any(abs(d) < margin for d in differences):
                continue
            valid += 1
            actions = tuple(int(d > 0) for d in differences)
            key = "".join(map(str, actions))
            value = policy_value(actions)
            edit = abs(w - baseline[0]) + abs(b - baseline[1])
            row = policies.setdefault(key, {
                "actions": list(actions), "value": value,
                "minimum_l1": edit, "witness": [w, b], "grid_points": 0,
            })
            row["grid_points"] += 1
            if edit < row["minimum_l1"]:
                row.update(minimum_l1=edit, witness=[w, b])
    best_value = max(row["value"] for row in policies.values())
    best_edit = min(row["minimum_l1"] for row in policies.values()
                    if row["value"] == best_value)
    best = [row for row in policies.values()
            if row["value"] == best_value and row["minimum_l1"] == best_edit]
    return {
        "total_grid_points": 1681,
        "feasible_grid_points": valid,
        "feasible_policy_count": len(policies),
        "global_value": fraction_text(best_value),
        "secondary_minimum_l1": fraction_text(best_edit),
        "optimal_policy_witnesses": [
            {"actions": row["actions"],
             "theta": [fraction_text(v) for v in row["witness"]]}
            for row in best
        ],
        "all_feasible_policies": [
            {"actions": row["actions"],
             "value": fraction_text(row["value"]),
             "minimum_l1": fraction_text(row["minimum_l1"]),
             "witness": [fraction_text(v) for v in row["witness"]],
             "grid_points": row["grid_points"]}
            for _, row in sorted(policies.items())
        ],
    }


def solve_case(case, protocol):
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp

    COUNTS['mathematical_examples_started'] += 1
    nvar = 16
    lower_theta = [F(-1, 2), F(-7, 10)]
    upper_theta = [F(1, 2), F(3, 10)]
    baseline = [F(0), F(-1, 5)]
    margin = F(1, 20)
    y_index = lambda s, a: 2 + 2 * s + a
    x_index = lambda s, a: 8 + 2 * s + a
    rows, lows, highs, row_names, big_m = [], [], [], [], []

    def add(name, coefficients, lower=None, upper=None):
        row = np.zeros(nvar, dtype=np.float64)
        for index, value in coefficients.items():
            row[index] = float(value)
        rows.append(row)
        lows.append(-np.inf if lower is None else float(lower))
        highs.append(np.inf if upper is None else float(upper))
        row_names.append(name)

    for s in range(3):
        add("one_hot_" + str(s), {y_index(s, 0): 1, y_index(s, 1): 1}, 1, 1)
        for a in range(2):
            add("occupancy_link_" + str(s) + "_" + str(a),
                {x_index(s, a): 1, y_index(s, a): -1}, upper=0)
            sign = 2 * a - 1
            direction = [F(sign * case["features"][s]), F(sign)]
            minimum = sum(d * (lo if d >= 0 else hi)
                          for d, lo, hi in zip(direction, lower_theta, upper_theta))
            m = max(F(0), margin - minimum)
            big_m.append({"state": s, "winner": a,
                          "minimum_box_difference": fraction_text(minimum),
                          "M": fraction_text(m)})
            add("margin_" + str(s) + "_" + str(a),
                {0: direction[0], 1: direction[1], y_index(s, a): -m},
                lower=margin - m)
    add("root_flow", {x_index(0, 0): 1, x_index(0, 1): 1}, 1, 1)
    for s in [1, 2]:
        add("child_flow_" + str(s),
            {x_index(s, 0): 1, x_index(s, 1): 1, x_index(0, 1): F(-1, 2)},
            0, 0)
    for j in range(2):
        add("absolute_positive_" + str(j), {j: 1, 14 + j: -1},
            upper=baseline[j])
        add("absolute_negative_" + str(j), {j: -1, 14 + j: -1},
            upper=-baseline[j])

    rewards = [F(1, 10), F(-3, 10), F(1), F(-1), F(-1), F(1)]
    utility = np.zeros(nvar)
    utility[8:14] = [float(v) for v in rewards]
    integrality = np.zeros(nvar, dtype=np.int32)
    integrality[2:8] = 1
    lb = np.zeros(nvar)
    ub = np.ones(nvar)
    lb[:2] = [float(v) for v in lower_theta]
    ub[:2] = [float(v) for v in upper_theta]
    ub[14:] = 0.5
    bounds = Bounds(lb, ub)
    options = dict(protocol["scipy_milp_options"])
    calls = []

    def run(label, objective):
        A = np.vstack(rows)
        lo, hi = np.asarray(lows), np.asarray(highs)
        start = time.perf_counter()
        COUNTS['milp_calls_attempted'] += 1
        res = milp(objective, integrality=integrality, bounds=bounds,
                   constraints=LinearConstraint(A, lo, hi), options=options)
        COUNTS["milp_calls_completed"] += 1
        entry = {
            "label": label, "status": int(res.status), "success": bool(res.success),
            "message": str(res.message), "wall_seconds": time.perf_counter() - start,
            "mip_node_count": None if res.get("mip_node_count") is None else int(res.mip_node_count),
            "mip_gap": None if res.get("mip_gap") is None else float(res.mip_gap),
            "mip_dual_bound": None if res.get("mip_dual_bound") is None else float(res.mip_dual_bound),
            "objective": None if res.fun is None else float(res.fun),
            "vector": None if res.x is None else res.x.tolist(),
        }
        calls.append(entry)
        write(case["name"] + "_" + label + "_SOLVER.json", entry)
        if not res.success or res.status != 0 or res.x is None or not np.isfinite(res.x).all():
            raise RuntimeError("MILP did not complete successfully: " + label)
        values = A @ res.x
        violation = max(float(np.max(np.maximum(lo - values, 0))),
                        float(np.max(np.maximum(values - hi, 0))),
                        float(np.max(np.maximum(lb - res.x, 0))),
                        float(np.max(np.maximum(res.x - ub, 0))))
        integer_error = float(np.max(np.abs(res.x[2:8] - np.rint(res.x[2:8]))))
        if violation > protocol["numeric_check_tolerance"] or integer_error > protocol["numeric_check_tolerance"]:
            raise RuntimeError("returned MILP numerical feasibility failed")
        actions = [int(np.argmax(res.x[2 + 2*s:4 + 2*s])) for s in range(3)]
        differences = [F.from_float(float(res.x[0])) * x
                       + F.from_float(float(res.x[1])) for x in case["features"]]
        actual_actions = [int(d > 0) for d in differences]
        if any(d == 0 for d in differences) or actual_actions != actions:
            raise RuntimeError("rounded mathematical score policy differs from binary policy")
        return res, actions, {
            "maximum_numeric_violation": violation,
            "maximum_integrality_error": integer_error,
            "exact_stored_word_policy_matches_binary": True,
            "exact_stored_word_minimum_margin": fraction_text(min(abs(d) for d in differences)),
            "exact_stored_word_meets_rational_margin": all(abs(d) >= margin for d in differences),
            "exact_stored_word_in_box": all(lo_ <= F.from_float(float(v)) <= hi_
                                           for v, lo_, hi_ in zip(res.x[:2], lower_theta, upper_theta)),
            "policy_value_exact": fraction_text(policy_value(actions)),
        }

    primary, primary_actions, primary_checks = run("primary", -utility)
    target_value = policy_value(primary_actions)
    add("frozen_primary_utility_for_secondary",
        {8+i: reward for i, reward in enumerate(rewards)}, target_value, target_value)
    objective = np.zeros(nvar)
    objective[14:] = 1
    secondary, actions, secondary_checks = run("secondary_l1", objective)

    # This exact oracle is called only after both numerical endpoints are saved.
    exact = exact_grid(case)
    exact_value = F(exact["global_value"])
    exact_edit = F(exact["secondary_minimum_l1"])
    numeric_tolerance = protocol["numeric_check_tolerance"]
    actual_edit = abs(float(secondary.x[0]) - float(baseline[0])) + abs(
        float(secondary.x[1]) - float(baseline[1]))
    if policy_value(primary_actions) != exact_value or policy_value(actions) != exact_value:
        raise RuntimeError("MILP policy fails exact global-value oracle")
    if abs(actual_edit - float(exact_edit)) > numeric_tolerance:
        raise RuntimeError("MILP secondary edit fails exact oracle")
    if abs(float(utility @ secondary.x) - float(exact_value)) > numeric_tolerance:
        raise RuntimeError("occupancy objective fails exact policy evaluation")
    return {
        "name": case["name"], "features": case["features"],
        "all_states_positive_margin_required": fraction_text(margin),
        "big_m": big_m, "milp_calls": calls,
        "primary_checks": primary_checks, "secondary_checks": secondary_checks,
        "baseline_actions": [0, 0, 0], "baseline_root_value": "1/10",
        "final_actions": actions, "final_theta_float": secondary.x[:2].tolist(),
        "final_occupancy": secondary.x[8:14].tolist(),
        "exact_oracle": exact,
        "status": "PASS_MATHEMATICAL_CONTROL_NUMERIC_ORACLE_AGREEMENT",
        "not_a_finite_precision_model_admission": True,
    }


def main():
    OUT.mkdir(mode=0o700)
    started = time.perf_counter()
    result = {"schema": "hepta.finite-head-global-utility-control.v1", "status": "FAIL",
              "counts": COUNTS, "cases": []}
    exit_code = 1
    try:
        import numpy as np
        import scipy
        protocol_bytes = (ROOT / "PROTOCOL.json").read_bytes()
        protocol = json.loads(protocol_bytes)
        if len(sys.argv) != 2 or sys.argv[1] != hashlib.sha256(protocol_bytes).hexdigest():
            raise RuntimeError("protocol SHA argument mismatch")
        if digest(__file__) != protocol["source_sha256"]:
            raise RuntimeError("source identity mismatch")
        if np.__version__ != protocol["profile"]["numpy"] or scipy.__version__ != protocol["profile"]["scipy"]:
            raise RuntimeError("numeric environment version mismatch")
        if digest(sys.executable) != protocol["profile"]["python_sha256"]:
            raise RuntimeError("Python identity mismatch")
        result["protocol_sha256"] = sys.argv[1]
        result["profile"] = {"python": sys.version, "numpy": np.__version__,
                             "scipy": scipy.__version__, "platform": platform.platform()}
        for case in protocol["cases"]:
            result["cases"].append(solve_case(case, protocol))
            COUNTS["mathematical_examples_completed"] += 1
        result["status"] = "PASS_TWO_FIXED_MATHEMATICAL_CONTROLS"
        exit_code = 0
    except BaseException as exc:
        result["error"] = repr(exc)
        result["traceback"] = traceback.format_exc()
    result["wall_seconds"] = time.perf_counter() - started
    write("RESULT.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    manifest = [{"path": p.name, "bytes": p.stat().st_size, "sha256": digest(p)}
                for p in sorted(OUT.iterdir()) if p.is_file()]
    write("OUTPUT_MANIFEST.json", manifest)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
