#!/usr/bin/env python3
"""Exact, deterministic mathematical fixtures; no product or model evaluation.

Run: python verify_exact_conditions.py --output RESULTS.json
Only the Python standard library is used. All matrix arithmetic is rational.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time


def matrix(rows):
    assert rows and rows[0] and len({len(row) for row in rows}) == 1
    return [[F(value) for value in row] for row in rows]


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    assert len(a[0]) == len(b)
    return [[sum(x * y for x, y in zip(row, col)) for col in transpose(b)] for row in a]


def add(a, b, sign=1):
    assert len(a) == len(b) and len(a[0]) == len(b[0])
    return [[x + sign * y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def identity(n):
    return matrix([[int(i == j) for j in range(n)] for i in range(n)])


def zero(rows, columns):
    return matrix([[0] * columns for _ in range(rows)])


def rank(a):
    a = [row[:] for row in a]
    row = 0
    for col in range(len(a[0])):
        pivot = next((r for r in range(row, len(a)) if a[r][col]), None)
        if pivot is None:
            continue
        a[row], a[pivot] = a[pivot], a[row]
        divisor = a[row][col]
        a[row] = [v / divisor for v in a[row]]
        for r in range(len(a)):
            if r != row:
                factor = a[r][col]
                a[r] = [x - factor * y for x, y in zip(a[r], a[row])]
        row += 1
        if row == len(a):
            break
    return row


def inverse(a):
    n = len(a)
    assert len(a[0]) == n
    augmented = [row[:] + tail for row, tail in zip(a, identity(n))]
    for col in range(n):
        pivot = next(r for r in range(col, n) if augmented[r][col])
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        divisor = augmented[col][col]
        augmented[col] = [x / divisor for x in augmented[col]]
        for r in range(n):
            if r != col:
                factor = augmented[r][col]
                augmented[r] = [x - factor * y for x, y in zip(augmented[r], augmented[col])]
    result = [row[n:] for row in augmented]
    assert multiply(a, result) == multiply(result, a) == identity(n)
    return result


def squared_norm(a):
    return sum(x * x for row in a for x in row)


def rank_one_pseudoinverse(a):
    assert rank(a) == 1
    col = next(c for c in range(len(a[0])) if any(row[c] for row in a))
    u = [[row[col]] for row in a]
    pivot = next(r for r in range(len(a)) if u[r][0])
    v_t = [[x / u[pivot][0] for x in a[pivot]]]
    assert multiply(u, v_t) == a
    denominator = squared_norm(u) * squared_norm(v_t)
    result = [[x / denominator for x in row] for row in multiply(transpose(v_t), transpose(u))]
    ap, pa = multiply(a, result), multiply(result, a)
    assert multiply(ap, a) == a and multiply(pa, result) == result
    assert ap == transpose(ap) and pa == transpose(pa)
    return result


def circuit(a, b, inputs):
    return multiply(b, multiply(a, inputs))


def commit_model(a, b, da, db, inputs, order, full_read_set):
    """Serial atomic-commit abstraction, not a real concurrency/SQLite test."""
    state = {"A": a, "B": b}
    versions = {"A": 0, "B": 0}
    patch = {"A": da, "B": db}
    accepted = []
    for name in order:
        read_set = ("A", "B") if full_read_set else (name,)
        ok = all(versions[key] == 0 for key in read_set)
        accepted.append({"writes": name, "accepted": ok})
        if ok:
            state[name] = add(state[name], patch[name])
            versions[name] += 1
    return {"order": order, "accepted": accepted, "versions": versions,
            "outputs": circuit(state["A"], state["B"], inputs)}


def evaluate():
    checks = {}
    old = matrix([[1, -1], [0, 0], [1, 1]])
    new = matrix([[0, 1], [1, 2], [1, 1]])
    w = matrix([[1, 2, 3], [-1, 1, 2]])
    desired_delta = matrix([[4, 8], [-2, -4]])
    target = add(multiply(w, new), desired_delta)
    projector = add(identity(3), multiply(multiply(old, inverse(multiply(transpose(old), old))), transpose(old)), -1)
    v = multiply(projector, new)
    pinv = rank_one_pseudoinverse(v)
    update = multiply(multiply(desired_delta, pinv), projector)
    candidate = add(w, update)
    old_drift = add(multiply(candidate, old), multiply(w, old), -1)
    new_error = add(multiply(candidate, new), target, -1)
    checks["A_old_features_rank_2_of_3"] = rank(old) == 2
    checks["A_orthogonal_nullspace_projector"] = (multiply(projector, projector) == projector == transpose(projector) and multiply(projector, old) == zero(3, 2))
    checks["A_new_target_compatible"] = multiply(multiply(desired_delta, pinv), v) == desired_delta
    checks["A_old_outputs_exactly_preserved"] = old_drift == zero(2, 2)
    checks["A_nonzero_update_exactly_reaches_new_targets"] = squared_norm(update) > 0 and new_error == zero(2, 2)
    a_result = {"old_features": old, "new_features": new, "initial_readout": w,
                "new_targets": target, "projector": projector, "projected_new_features": v,
                "projected_new_features_pseudoinverse": pinv, "readout_update": update,
                "old_outputs_before": multiply(w, old), "old_outputs_after": multiply(candidate, old),
                "new_outputs_after": multiply(candidate, new), "old_drift_squared": squared_norm(old_drift),
                "new_target_error_squared": squared_norm(new_error)}
    incompatible = matrix([[4, 9], [-2, -4]])
    relation = matrix([[-2], [1]])
    relation_v, relation_d = multiply(v, relation), multiply(incompatible, relation)
    checks["A_negative_control_has_exact_incompatibility_witness"] = (relation_v == zero(3, 1) and relation_d != zero(2, 1))
    negative = {"desired_increment": incompatible, "column_relation": relation,
                "projected_features_times_relation": relation_v,
                "desired_increment_times_relation": relation_d,
                "compatible": False}
    full = matrix([[1, -1, 0], [0, 0, 1], [1, 1, 1]])
    right_inverse = inverse(full)
    unique_preserving = multiply(zero(2, 3), right_inverse)
    checks["B_old_features_full_row_rank"] = rank(full) == 3 and multiply(full, right_inverse) == identity(3)
    checks["B_unique_exact_preserving_update_is_zero"] = unique_preserving == zero(2, 3)
    checks["B_nonzero_desired_increment_remains_unreachable"] = (squared_norm(desired_delta) > 0 and multiply(unique_preserving, new) == zero(2, 2))
    checks["B_attempted_nonzero_update_breaks_old_outputs"] = squared_norm(multiply(update, full)) > 0
    b_result = {"old_features": full, "rank": rank(full), "right_inverse": right_inverse,
                "unique_exact_preserving_update": unique_preserving, "new_desired_increment": desired_delta,
                "new_error_squared_under_preservation": squared_norm(desired_delta),
                "attempted_update": update, "attempted_old_drift": multiply(update, full),
                "proof_boundary": "The exact right-inverse is a finite rank certificate; impossibility follows algebraically, not from an optimizer failing."}
    ca, cb = identity(2), matrix([[1, 0]])
    da, db = matrix([[0, 0], [1, 0]]), matrix([[0, 1]])
    inputs = matrix([[1, -1], [0, 0]])
    baseline = circuit(ca, cb, inputs)
    only_a, only_b = circuit(add(ca, da), cb, inputs), circuit(ca, add(cb, db), inputs)
    joint = circuit(add(ca, da), add(cb, db), inputs)
    cross = circuit(da, db, inputs)
    checks["C_each_disjoint_edit_preserves_old_outputs"] = only_a == only_b == baseline
    checks["C_joint_edit_fails_by_cross_term"] = joint != baseline and add(joint, baseline, -1) == cross
    commit_results = []
    for order in (["A", "B"], ["B", "A"]):
        writes_only = commit_model(ca, cb, da, db, inputs, order, False)
        full_reads = commit_model(ca, cb, da, db, inputs, order, True)
        assert all(x["accepted"] for x in writes_only["accepted"]) and writes_only["outputs"] == joint
        assert [x["accepted"] for x in full_reads["accepted"]] == [True, False] and full_reads["outputs"] == baseline
        commit_results.append({"write_only_version_checks": writes_only, "full_read_set_version_checks": full_reads})
    checks["C_abstract_full_read_set_rejects_second_stale_edit_in_both_orders"] = True
    c_result = {"A": ca, "B": cb, "delta_A": da, "delta_B": db, "old_inputs": inputs,
                "old_outputs": baseline, "only_A_outputs": only_a, "only_B_outputs": only_b,
                "joint_outputs": joint, "cross_term": cross, "joint_old_drift_squared": squared_norm(cross),
                "atomic_commit_abstraction": commit_results}
    assert all(checks.values()), checks
    return {"schema": "exact-cell-compatibility-fixtures-v1", "evidence_class": "mathematical_toy_validation",
            "arithmetic": "Python fractions.Fraction; exact rational strings n or n/d; no tolerance or random seed",
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "case_A_compatible_nullspace_edit": a_result,
            "case_A_incompatible_negative_control": negative,
            "case_B_full_rank_no_nonzero_preserving_edit": b_result,
            "case_C_disjoint_writes_joint_failure": c_result, "checks": checks,
            "limits": ["No repository implementation, Q24 inference, provider, user trace, model, training loop, or hidden test set is executed.",
                       "No product capability, learning efficiency, quality improvement, consensus security or cross-user transfer is established.",
                       "The read-set scenario is a serial atomic-commit abstraction with monotonic versions, not an empirical concurrent transaction test.",
                       "Exact affine retention assumptions do not imply the product uses exact retention or full-rank old features."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("RESULTS.json"))
    args = parser.parse_args()
    started = time.process_time_ns()
    result = evaluate()
    cpu_ns = time.process_time_ns() - started
    payload = (json.dumps(result, sort_keys=True, indent=2, default=str) + "\n").encode()
    args.output.write_bytes(payload)
    print(json.dumps({"output": str(args.output.resolve()), "sha256": hashlib.sha256(payload).hexdigest(),
                      "checks": len(result["checks"]), "all_checks_pass": True,
                      "evaluation_process_cpu_ns": cpu_ns, "evidence_class": result["evidence_class"]}))


if __name__ == "__main__":
    main()
