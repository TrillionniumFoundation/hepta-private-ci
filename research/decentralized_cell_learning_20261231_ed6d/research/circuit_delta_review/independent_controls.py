#!/usr/bin/env python3
"""Exact interpretation controls for the 488f Cell stability audit.

No existing qualification panel is imported or rerun. These are six small,
deterministic algebraic controls, not neural training or native HIA execution.
"""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import platform
import sys

import numpy as np


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def exact(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: exact(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [exact(item) for item in value]
    return value


def ceil_fraction(value):
    return -((-value.numerator) // value.denominator)


def refresh_control():
    # B=1, D=2, q=0. New states are zero immediately, but the old
    # history is not fully refreshed until state time B+D=3.
    states = {-2: F(1), -1: F(1), 0: F(1)}
    for event in range(6):
        states[event + 1] = F(0)
    records = []
    for t in range(7):
        observed = max(states[s] for s in range(t - 2, t + 1))
        bound = F(1) if t // 3 == 0 else F(0)
        require(observed <= bound, "complete-history bound failed")
        records.append({"state_time": t, "current": states[t],
                        "history_max": observed, "bound": bound})
    require(records[1]["current"] == 0 and records[1]["history_max"] == 1,
            "the current-state/history distinction was not exercised")
    require(records[2]["history_max"] == 1 and records[3]["history_max"] == 0,
            "B+D refresh boundary is not exact")
    return {"id": "whole_history_refresh_boundary", "B": 1, "D": 2, "q": F(0),
            "records": records, "scope": "finite exact illustration of the existing upstream theorem"}


def different_fixed_points():
    # Each mode has Lipschitz constant 1/2, with fixed points 0 and 2.
    x = F(4, 3)
    orbit = [x]
    for event in range(12):
        x = x / 2 + (event % 2)
        orbit.append(x)
    expected = [F(4, 3) if t % 2 == 0 else F(2, 3) for t in range(13)]
    require(orbit == expected, "exact alternating two-cycle failed")
    require(F(0) / 2 == 0 and F(2) / 2 + 1 == 2, "fixed-point check failed")
    numeric = np.float64(4 / 3)
    float_orbit = [float(numeric)]
    for event in range(12):
        numeric = numeric / np.float64(2) + np.float64(event % 2)
        float_orbit.append(float(numeric))
    discrepancy = float(np.max(np.abs(np.array(float_orbit) -
                                      np.array([float(x) for x in expected]))))
    require(discrepancy <= 8 * np.finfo(np.float64).eps, "float mirror diverged")
    return {"id": "common_gain_without_common_fixed_point", "q": F(1, 2),
            "mode_fixed_points": [F(0), F(2)], "exact_orbit": orbit,
            "float64_max_deviation_from_exact": discrepancy,
            "conclusion": "bounded period two; a common contraction constant alone does not imply convergence to one point"}


def reset_discontinuity():
    def update(x):
        return x / 2 + (1 if x < 1 else 0)
    x = F(2, 3)
    orbit = [x]
    for _ in range(12):
        x = update(x)
        orbit.append(x)
    require(orbit == [F(2, 3) if t % 2 == 0 else F(4, 3) for t in range(13)],
            "reset two-cycle failed")
    ratios = []
    for power in (3, 6, 9, 12):
        delta = F(1, 2 ** power)
        ratio = abs(update(1 - delta) - update(1 + delta)) / (2 * delta)
        require(ratio == (1 - delta) / (2 * delta), "jump ratio formula failed")
        require(ratio > F(1, 2), "cross-boundary ratio did not exceed branch slope")
        ratios.append({"delta": delta, "cross_boundary_ratio": ratio})
    return {"id": "reset_branch_slopes_do_not_bound_the_jump",
            "branch_slope": F(1, 2), "threshold": 1,
            "formula": "F(x)=x/2+1 when x<1, otherwise x/2",
            "exact_orbit": orbit, "ratios": ratios,
            "conclusion": "no global finite Lipschitz constant across the reset threshold"}


def mismatched_reads():
    left_history = {-1: F(0), 0: F(1)}
    right_history = {-1: F(0), 0: F(1)}
    historical_error = max(abs(left_history[t] - right_history[t]) for t in (-1, 0))
    left_next = left_history[0] / 2
    right_next = right_history[-1] / 2
    error = abs(left_next - right_next)
    claimed_zero_forcing_upper = historical_error / 2
    matched_error = abs(left_history[0] / 2 - right_history[0] / 2)
    require(historical_error == 0 and error == F(1, 2), "mismatched-read witness failed")
    require(error > claimed_zero_forcing_upper and matched_error == 0, "control failed")
    return {"id": "two_track_read_time_mismatch",
            "both_initial_histories": left_history, "q": F(1, 2), "B": 1, "D": 1,
            "left_source_time": 0, "right_source_time": -1,
            "historical_same_time_error": historical_error,
            "new_error": error, "false_R_zero_upper": claimed_zero_forcing_upper,
            "one_step_required_extra_forcing": error,
            "matched_read_control_error": matched_error,
            "conclusion": "each individual fixed-point iteration remains admissible; the two-track error recurrence needs aligned read times or a time-mismatch forcing bound"}


def coefficient_rounding():
    unit = 2 ** 16
    a = F(1)
    c = F(2 * unit - 1, 2 * unit)
    A = ceil_fraction(unit * a)
    C = ceil_fraction(unit * c)
    original = a * c
    rounded = F(A * C, unit * unit)
    require(original < 1 and rounded == 1, "rounding-margin witness failed")
    upper_orbit = [1]
    for _ in range(8):
        upper_orbit.append(ceil_fraction(rounded * upper_orbit[-1]))
    require(upper_orbit == [1] * 9, "rounded identity envelope failed")
    return {"id": "upward_coefficient_rounding_consumes_contraction_margin",
            "Q": unit, "a": a, "c": c, "A": A, "C": C,
            "unquantized_product": original, "quantized_product": rounded,
            "upper_bound_orbit_from_one": upper_orbit,
            "scope": "exact arithmetic interpretation; no HIA or VM execution"}


def bounded_bias_edit():
    q, epsilon = F(1, 2), F(1, 8)
    radius = epsilon / (1 - q)
    x = F(0)
    rows = []
    for t in range(17):
        closed_form = radius * (1 - q ** t)
        require(x == closed_form and x <= radius, "bias-edit envelope failed")
        rows.append({"t": t, "error_from_ideal_zero": x,
                     "radius": radius, "closed_form": closed_form})
        x = q * x + epsilon
    require(radius == F(1, 4) and rows[-1]["error_from_ideal_zero"] > F(6, 25),
            "persistent nonzero error witness failed")
    return {"id": "uniform_bias_edit_has_error_radius_not_ideal_point_convergence",
            "q": q, "normalized_epsilon": epsilon, "radius": radius,
            "exact_rows": rows,
            "conclusion": "the edited affine map converges to 1/4, not the ideal map's fixed point 0"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    checks = [refresh_control(), different_fixed_points(), reset_discontinuity(),
              mismatched_reads(), coefficient_rounding(), bounded_bias_edit()]
    result = {
        "schema": "hepta.cell.circuit-independent-interpretation-controls.v1",
        "upstream_audit_commit": "488f4f49a2ad08048acdfdf19df843ce93eea4c5",
        "success": True, "named_controls": len(checks),
        "upstream_qualification_panels_rerun": 0,
        "new_training_or_user_data": 0,
        "native_hia_or_vm_executions": 0,
        "python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
        "exact_arithmetic": "fractions.Fraction",
        "float_arithmetic_scope": "one float64 mirror of the explicitly known two-cycle",
        "checks": exact(checks),
        "boundary": "finite demonstrations and algebraic counterexamples, not empirical neural gain certificates or full-system RSI"
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"success": True, "named_controls": len(checks),
                      "upstream_panels_rerun": 0, "output": str(args.output)}))


if __name__ == "__main__":
    main()
