#!/usr/bin/env python3
"""Exact, bounded two-cell credit qualification. Uses only Python's stdlib."""

import argparse
from collections import Counter
from fractions import Fraction as Q
import hashlib
import itertools
import json
from pathlib import Path
import platform
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
PROTOCOL_PATH = ROOT / "PROTOCOL.json"


def json_text(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rational_tree(value):
    if isinstance(value, Q):
        return str(value)
    if isinstance(value, dict):
        return {key: rational_tree(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [rational_tree(item) for item in value]
    return value


def inputs(family, horizon):
    if family == "impulse_first":
        values = [(1, 0)] + [(0, 0)] * (horizon - 1)
    elif family == "impulse_second":
        values = [(0, 1)] + [(0, 0)] * (horizon - 1)
    elif family == "constant_opposed":
        values = [(1, -1)] * horizon
    elif family == "quarter_turn":
        period = ((1, 0), (0, 1), (-1, 0), (0, -1))
        values = [period[t % 4] for t in range(horizon)]
    else:
        raise ValueError(f"Unknown frozen input family: {family}")
    return [[Q(item) for item in row] for row in values]


def forward(matrix, theta, sequence, counter, label):
    """State-only implementation: deliberately does not use any Jacobian."""
    counter[label + "_rollouts"] += 1
    counter[label + "_transitions"] += len(sequence)
    zero = matrix[0][0] * 0
    h = [zero, zero]
    for x in sequence:
        h = [matrix[0][0] * h[0] + matrix[0][1] * h[1] + theta[0] * x[0],
             matrix[1][0] * h[0] + matrix[1][1] * h[1] + theta[1] * x[1]]
    return h[1]


def coupled(matrix, theta, sequence, counter):
    counter["coupled_reference_rollouts"] += 1
    counter["coupled_reference_transitions"] += len(sequence)
    h, sensitivity, trace = [Q(0)] * 2, [[Q(0)] * 2 for _ in range(2)], [Q(0)] * 2
    max_state, max_sensitivity = Q(0), Q(0)
    for x in sequence:
        h = [sum(matrix[i][j] * h[j] for j in range(2)) + theta[i] * x[i] for i in range(2)]
        sensitivity = [[sum(matrix[i][k] * sensitivity[k][j] for k in range(2))
                        + (x[i] if i == j else 0) for j in range(2)] for i in range(2)]
        trace = [matrix[i][i] * trace[i] + x[i] for i in range(2)]
        max_state = max(max_state, *(abs(item) for item in h))
        max_sensitivity = max(max_sensitivity, *(sum(abs(v) for v in row) for row in sensitivity))
    return h, sensitivity, trace, max_state, max_sensitivity


def central_difference(matrix, theta, sequence, target, epsilon, counter, label):
    values = []
    for i in range(2):
        plus, minus = list(theta), list(theta)
        plus[i] += epsilon
        minus[i] -= epsilon
        y_plus = forward(matrix, plus, sequence, counter, label)
        y_minus = forward(matrix, minus, sequence, counter, label)
        values.append(((y_plus - target) ** 2 - (y_minus - target) ** 2) / (4 * epsilon))
    return values


def evaluate(protocol, horizon, family, theta, target, counter):
    matrix = [[Q(v) for v in row] for row in protocol["matrix"]]
    sequence = inputs(family, horizon)
    h, sensitivity, trace, max_state, max_sensitivity = coupled(matrix, theta, sequence, counter)
    error = h[1] - target
    loss = error * error / 2
    gradients = {"exact_coupled": [error * v for v in sensitivity[1]],
                 "diagonal_broadcast": [error * v for v in trace],
                 "diagonal_readout": [Q(0), error * trace[1]]}
    exact = gradients["exact_coupled"]
    fd_exact = central_difference(matrix, theta, sequence, target,
                                  Q(protocol["fraction_finite_difference_epsilon"]), counter, "fraction_fd")
    fd_float = central_difference([[float(v) for v in row] for row in matrix],
                                  list(map(float, theta)), [list(map(float, x)) for x in sequence],
                                  float(target), float(Q(protocol["float_finite_difference_epsilon"])),
                                  counter, "float_fd")
    fd_errors = [abs(fd_float[i] - float(exact[i])) for i in range(2)]
    updates = {}
    for method, gradient in gradients.items():
        updated = [theta[i] - Q(protocol["step_size"]) * gradient[i] for i in range(2)]
        new_output = forward(matrix, updated, sequence, counter, "update")
        new_loss = (new_output - target) ** 2 / 2
        updates[method] = {"theta": updated, "output": new_output, "loss": new_loss,
                           "loss_change": new_loss - loss,
                           "true_gradient_dot_proposed_gradient": sum(a * b for a, b in zip(exact, gradient)),
                           "sign_reversals": sum(a * b < 0 for a, b in zip(exact, gradient)),
                           "missing_nonzero_coordinates": sum(a != 0 and b == 0 for a, b in zip(exact, gradient)),
                           "spurious_nonzero_coordinates": sum(a == 0 and b != 0 for a, b in zip(exact, gradient))}
    infinity_bound = 8 * (1 - Q(7, 8) ** horizon)
    spectral_bound = Q(8, 3) * (1 - Q(5, 8) ** horizon)
    exact_change = updates["exact_coupled"]["loss_change"]
    checks = {"fraction_central_difference": fd_exact == exact,
              "float_central_difference": all(fd_errors[i] <= protocol["float_absolute_tolerance"]
                  + protocol["float_relative_tolerance"] * abs(float(exact[i])) for i in range(2)),
              "state_bound": max_state <= max(map(abs, theta)) * infinity_bound,
              "sensitivity_infinity_bound": max_sensitivity <= infinity_bound,
              "readout_spectral_bound": sum(v * v for v in sensitivity[1]) <= spectral_bound ** 2,
              "exact_update_descent": exact_change < 0 if any(exact) else exact_change == 0}
    return {"horizon": horizon, "input_family": family, "theta": theta, "target": target,
            "output": h[1], "loss": loss, "state": h, "sensitivity": sensitivity, "diagonal_trace": trace,
            "gradients": gradients, "fraction_central_difference": fd_exact,
            "float_central_difference": fd_float, "float_absolute_errors": fd_errors,
            "max_state_absolute_value": max_state, "max_sensitivity_infinity_norm": max_sensitivity,
            "state_unit_input_bound": infinity_bound, "spectral_sensitivity_bound": spectral_bound,
            "updates": updates, "checks": checks}


def counterexample_matches(row):
    return (row["gradients"]["exact_coupled"] == [Q(9, 64), Q(0)]
            and row["gradients"]["diagonal_broadcast"] == [Q(-3, 16), Q(0)]
            and row["loss"] == Q(9, 128)
            and row["updates"]["diagonal_broadcast"]["loss_change"] == Q(3537, 524288)
            and row["updates"]["exact_coupled"]["loss_change"] == Q(-40743, 8388608))


def verify_freeze(commit, expected_digest):
    freeze_path = ROOT / "FREEZE.json"
    if digest(freeze_path) != expected_digest:
        raise ValueError("FREEZE.json differs from the expected digest")
    freeze = json.loads(freeze_path.read_text())
    repo = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip())
    resolved = subprocess.check_output(["git", "rev-parse", "--verify", commit + "^{commit}"], cwd=ROOT, text=True).strip()
    for name, expected in {**freeze["files"], "FREEZE.json": expected_digest}.items():
        path = ROOT / name
        if path.parent != ROOT or digest(path) != expected:
            raise ValueError(f"Frozen local file differs: {name}")
        committed = subprocess.check_output(["git", "show", resolved + ":" + path.relative_to(repo).as_posix()], cwd=ROOT)
        if hashlib.sha256(committed).hexdigest() != expected:
            raise ValueError(f"Frozen commit file differs: {name}")
    return resolved


def execute(protocol, commit, freeze_digest):
    resolved = verify_freeze(commit, freeze_digest)
    destination = ROOT / "results"
    destination.mkdir(exist_ok=False)
    started, cpu_started = time.perf_counter(), time.process_time()
    counter, failed, outcomes, families = Counter(), Counter(), Counter(), {}
    max_float_error, rows, counterexample = 0.0, 0, None
    try:
        with (destination / "raw_rows.jsonl").open("x") as raw:
            for horizon, family, parameters, target_text in itertools.product(
                    range(protocol["horizon_min"], protocol["horizon_max"] + 1),
                    protocol["input_families"], protocol["parameter_pairs"], protocol["targets"]):
                row = evaluate(protocol, horizon, family, list(map(Q, parameters)), Q(target_text), counter)
                row["row_id"] = rows
                raw.write(json.dumps(rational_tree(row), sort_keys=True, allow_nan=False) + "\n")
                rows += 1
                failed.update(name for name, passed in row["checks"].items() if not passed)
                max_float_error = max(max_float_error, *row["float_absolute_errors"])
                family_counts = families.setdefault(family, Counter())
                family_counts["rows"] += 1
                for method, update in row["updates"].items():
                    for suffix, condition in (("loss_increased", update["loss_change"] > 0),
                                              ("loss_unchanged", update["loss_change"] == 0),
                                              ("loss_decreased", update["loss_change"] < 0),
                                              ("has_sign_reversal", update["sign_reversals"] > 0),
                                              ("has_missing_coordinate", update["missing_nonzero_coordinates"] > 0),
                                              ("has_spurious_coordinate", update["spurious_nonzero_coordinates"] > 0)):
                        outcomes[method + "." + suffix] += int(condition)
                        family_counts[method + "." + suffix] += int(condition)
                if (horizon, family, parameters, target_text) == (2, "impulse_first", ["1", "0"], "0"):
                    counterexample = row
        if rows != protocol["expected_rows"]:
            failed["row_count"] += 1
        if counterexample is None or not counterexample_matches(counterexample):
            failed["analytic_counterexample"] += 1
        summary = {"schema": "hepta.cell_coupled_credit.results.v1", "rows": rows,
                   "qualification_passed": not failed, "failed_checks": failed,
                   "outcomes": outcomes, "by_input_family": families,
                   "max_float_central_difference_absolute_error": max_float_error,
                   "operation_counts": counter, "wall_seconds": time.perf_counter() - started,
                   "process_cpu_seconds": time.process_time() - cpu_started,
                   "scope": "Deterministic finite arithmetic qualification, not independent efficacy evidence."}
        (destination / "summary.json").write_text(json_text(summary))
        (destination / "counterexample.json").write_text(json_text(rational_tree(counterexample)))
        manifest = {"schema": "hepta.cell_coupled_credit.execution.v1", "freeze_commit": resolved,
                    "freeze_sha256": freeze_digest, "remote_publication_verified_by_runner": False,
                    "python": sys.version, "platform": platform.platform(), "native_hia_executed": False,
                    "outputs": {name: digest(destination / name) for name in
                                ("raw_rows.jsonl", "summary.json", "counterexample.json")}}
        (destination / "EXECUTION_MANIFEST.json").write_text(json_text(manifest))
        print(json_text(summary), end="")
        return 0 if not failed else 1
    except Exception as error:
        (destination / "failure.json").write_text(json_text({"rows_completed": rows,
            "error_type": type(error).__name__, "error": str(error), "operation_counts": counter}))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("development", help="Only the two disclosed known-answer sanity cases; no full sweep")
    run = sub.add_parser("execute", help="Full frozen sweep; creates results once and refuses overwrite")
    run.add_argument("--freeze-commit", required=True)
    run.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    protocol = json.loads(PROTOCOL_PATH.read_text())
    if args.command == "development":
        counter = Counter()
        row = evaluate(protocol, 2, "impulse_first", [Q(1), Q(0)], Q(0), counter)
        direct = evaluate(protocol, 1, "impulse_second", [Q(0), Q(1)], Q(0), counter)
        passed = counterexample_matches(row) and all(row["checks"].values()) and all(direct["checks"].values())
        print(json_text({"development_only": True, "cases": 2, "passed": passed,
                         "counterexample": rational_tree(row), "operation_counts": counter}), end="")
        return 0 if passed else 1
    return execute(protocol, args.freeze_commit, args.freeze_sha256)


if __name__ == "__main__":
    raise SystemExit(main())
