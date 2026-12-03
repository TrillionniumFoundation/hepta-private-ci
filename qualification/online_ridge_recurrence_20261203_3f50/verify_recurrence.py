#!/usr/bin/env python3
"""Exact online-ridge fixtures; no production learner or model is executed.

The pinned prior audit module supplies ordinary rational matrix arithmetic.
Its earlier evaluate() function is not run or counted again.
"""

import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import time


HELPER = Path(__file__).resolve().parents[1] / "decentralized_learning_20261202_3f50/math/verify_exact_conditions.py"
HELPER_SHA = "0061b463c204ea60c21b3a739e7d4b40bba3a0726f2b01d13a2707bf680829e3"
assert hashlib.sha256(HELPER.read_bytes()).hexdigest() == HELPER_SHA
SPEC = importlib.util.spec_from_file_location("exact_matrix_helpers", HELPER)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)
Q = 1 << 24


def scale(a, value):
    return [[F(value) * x for x in row] for row in a]


def outer(a, b):
    return M.multiply(a, M.transpose(b))


def system(prior, ridge, observations):
    a, b = scale(M.identity(len(prior[0])), ridge), scale(prior, ridge)
    for weight, z, y in observations:
        a = M.add(a, scale(outer(z, z), weight))
        b = M.add(b, scale(outer(y, z), weight))
    return a, b


def recurrence(a, b, p, w, observation):
    weight, z, y = observation
    pz = M.multiply(p, z)
    denominator = 1 + weight * M.multiply(M.transpose(z), pz)[0][0]
    if denominator <= 0:
        raise ValueError("nonpositive rank-one denominator")
    gain = scale(pz, weight / denominator)
    a_next = M.add(a, scale(outer(z, z), weight))
    b_next = M.add(b, scale(outer(y, z), weight))
    p_next = M.add(p, scale(outer(pz, pz), weight / denominator), -1)
    w_next = M.add(w, outer(M.add(y, M.multiply(w, z), -1), gain))
    return a_next, b_next, p_next, w_next, gain, denominator


def residual(w, a, b):
    return M.add(M.multiply(w, a), b, -1)


def gap(r, inverse):
    product = M.multiply(M.multiply(r, inverse), M.transpose(r))
    return sum(product[i][i] for i in range(len(product)))


def quantize(a):
    result = []
    for row in a:
        output = []
        for value in row:
            scaled = abs(value) * Q
            whole, remainder = divmod(scaled.numerator, scaled.denominator)
            magnitude = F(whole + (2 * remainder >= scaled.denominator), Q)
            output.append(-magnitude if value < 0 else magnitude)
        result.append(output)
    return result


def evaluate():
    checks = {}
    prior = M.matrix([[1, -1, 2], [0, F(3, 2), -2]])
    ridge = F(3, 2)
    old = [(F(1, 2), M.matrix([[1], [0], [1]]), M.matrix([[2], [-1]])),
           (F(2), M.matrix([[-1], [2], [1]]), M.matrix([[0], [3]]))]
    incoming = [(F(3, 4), M.matrix([[2], [-1], [1]]), M.matrix([[F(3, 2)], [-2]])),
                (F(1), M.matrix([[0], [3], [1]]), M.matrix([[1], [2]])),
                (F(2, 3), M.matrix([[1], [1], [1]]), M.matrix([[-2], [0]]))]
    a, b = system(prior, ridge, old)
    p = M.inverse(a)
    w = M.multiply(b, p)
    an, bn, pn, wn, gain, denominator = recurrence(a, b, p, w, incoming[0])
    checks["fixed_prior_rank_one_matches_fresh_direct_solve"] = wn == M.multiply(bn, M.inverse(an))
    checks["updated_inverse_is_exact_on_both_sides"] = M.multiply(an, pn) == M.multiply(pn, an) == M.identity(3)
    checks["gain_has_exact_normal_equation_identity"] = M.multiply(M.transpose(gain), an) == scale(M.transpose(incoming[0][1]), incoming[0][0])
    batch_a, batch_b = system(prior, ridge, old + incoming)
    batch_w = M.multiply(batch_b, M.inverse(batch_a))
    orders = []
    for order in itertools.permutations(range(3)):
        ca, cb, cp, cw = a, b, p, w
        for index in order:
            ca, cb, cp, cw, _, _ = recurrence(ca, cb, cp, cw, incoming[index])
        orders.append({"order": order, "exact_batch_match": ca == batch_a and cb == batch_b and cw == batch_w})
    checks["six_append_orders_match_one_batch_objective"] = all(row["exact_batch_match"] for row in orders)

    what = M.add(w, M.matrix([[F(1, 1024), 0, 0], [0, F(-1, 2048), F(1, 4096)]]))
    old_residual = residual(what, a, b)
    _, _, _, approximate_next, _, _ = recurrence(a, b, p, what, incoming[0])
    checks["exact_gain_preserves_nonzero_old_normal_residual"] = residual(approximate_next, an, bn) == old_residual != M.zero(2, 3)
    checks["old_residual_is_not_automatically_repaired"] = approximate_next != wn
    checks["preserved_residual_has_nonincreasing_fixed_prior_gap"] = gap(old_residual, pn) <= gap(old_residual, p)
    tilted_gain = M.add(gain, M.matrix([[F(1, 4096)], [F(-1, 2048)], [0]]))
    weight, z, y = incoming[0]
    innovation = M.add(y, M.multiply(what, z), -1)
    unrounded = M.add(what, outer(innovation, tilted_gain))
    rounded = quantize(unrounded)
    rounding = M.add(rounded, unrounded, -1)
    gain_residual = M.add(M.multiply(M.transpose(tilted_gain), an), scale(M.transpose(z), weight), -1)
    predicted_residual = M.add(M.add(old_residual, M.multiply(innovation, gain_residual)), M.multiply(rounding, an))
    checks["gain_error_and_rounding_residual_identity_is_exact"] = residual(rounded, an, bn) == predicted_residual
    checks["explicit_q24_rounding_error_within_half_unit"] = all(abs(v) <= F(1, 2 * Q) for row in rounding for v in row)

    _, _, recovered_p, recovered_w, _, removal_denominator = recurrence(an, bn, pn, wn, (-weight, z, y))
    checks["exact_admitted_rank_one_downdate_recovers_initial_solution"] = recovered_p == p and recovered_w == w and removal_denominator > 0
    near = recurrence(M.identity(2), M.matrix([[0, 0]]), M.identity(2), M.matrix([[0, 0]]),
                      (-(1 - F(1, Q)), M.matrix([[1], [0]]), M.matrix([[0]])))
    checks["positive_downdate_can_amplify_inverse_by_2_to_24"] = near[5] == F(1, Q) and near[2] == M.matrix([[Q, 0], [0, 1]])
    rejected = []
    for signed_weight in (F(-1), F(-2)):
        try:
            recurrence(M.identity(2), M.matrix([[0, 0]]), M.identity(2), M.matrix([[0, 0]]),
                       (signed_weight, M.matrix([[1], [0]]), M.matrix([[0]])))
        except ValueError as error:
            rejected.append({"weight": signed_weight, "reason": str(error)})
    checks["zero_and_negative_downdate_denominators_refused"] = len(rejected) == 2

    prior_delta = M.matrix([[F(1, 2), 0, 0], [0, F(-1, 2), F(1, 4)]])
    changed_b = M.add(bn, scale(prior_delta, ridge))
    changed_prior_solution = M.multiply(changed_b, pn)
    corrected = M.add(wn, scale(M.multiply(prior_delta, pn), ridge))
    checks["moving_prior_needs_additional_rhs_correction"] = corrected == changed_prior_solution and wn != changed_prior_solution
    gamma = F(2, 3)
    naive_a = M.add(scale(a, gamma), scale(outer(z, z), weight))
    naive_b = M.add(scale(b, gamma), scale(outer(y, z), weight))
    decayed_a = M.add(naive_a, scale(M.identity(3), (1 - gamma) * ridge))
    decayed_b = M.add(naive_b, scale(prior, (1 - gamma) * ridge))
    decayed_raw = [(gamma * wt, zi, yi) for wt, zi, yi in old] + [incoming[0]]
    direct_decayed_a, direct_decayed_b = system(prior, ridge, decayed_raw)
    naive_w = M.multiply(naive_b, M.inverse(naive_a))
    correct_decayed_w = M.multiply(decayed_b, M.inverse(decayed_a))
    checks["fixed_regularizer_decay_requires_diagonal_and_rhs_terms"] = (decayed_a == direct_decayed_a and decayed_b == direct_decayed_b and naive_w != correct_decayed_w)
    assert all(checks.values()), checks
    return {"schema": "exact-online-ridge-recurrence-v1", "evidence_class": "mathematical_toy_validation",
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "helper_sha256": HELPER_SHA, "arithmetic": "Exact fractions.Fraction; no random sampling or tolerance",
            "checks": checks, "prior": prior, "ridge": ridge, "old_observations": old, "incoming": incoming,
            "initial_A": a, "initial_B": b, "initial_W": w, "rank_one_W": wn,
            "rank_one_denominator": denominator, "permutations": orders,
            "residual_case": {"before": old_residual, "after_exact_gain": residual(approximate_next, an, bn),
                              "gap_before": gap(old_residual, p), "gap_after": gap(old_residual, pn),
                              "gain_residual": gain_residual, "q24_rounding_error": rounding,
                              "actual_combined_residual": residual(rounded, an, bn)},
            "downdate": {"admitted_denominator": removal_denominator, "near_boundary_denominator": near[5],
                         "near_boundary_inverse": near[2], "refusals": rejected},
            "moving_prior": {"delta": prior_delta, "corrected_W": corrected,
                             "uncorrected_error_squared": M.squared_norm(M.add(wn, changed_prior_solution, -1))},
            "decay": {"gamma": gamma, "fixed_regularizer_W": correct_decayed_w,
                      "naive_error_squared": M.squared_norm(M.add(naive_w, correct_decayed_w, -1))},
            "limits": ["No Rust learner, current permission, durable row membership, provider or model is executed.",
                       "This exact-arithmetic oracle does not qualify FP64 stability, production Q24 artifacts or throughput.",
                       "The Q24 fixture rounds exact rational coefficients halfway away from zero; it does not simulate FP64 solve error.",
                       "These checks do not rerun or extend the count of the prior 13 compatibility fixtures."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.process_time_ns()
    result = evaluate()
    elapsed = time.process_time_ns() - started
    data = (json.dumps(result, default=str, sort_keys=True, indent=2) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(data)
    print(json.dumps({"output": str(args.output.resolve()), "sha256": hashlib.sha256(data).hexdigest(),
                      "checks": len(result["checks"]), "all_pass": True,
                      "evaluation_cpu_ns": elapsed, "evidence_class": result["evidence_class"]}))


if __name__ == "__main__":
    main()
