"""Nine frozen source-only controls for internal rank-one Cell edits.

Await independent review before execution. All numerical inputs are synthetic
rational constants. No production owner, model, user trace, solver subprocess,
native compilation, network operation, or external optimizer is used.
Basic exact algebra helpers are reused from the same author's source-only
circuit_direct_edit candidate; the independent reference does not call the
rank-one or Woodbury formulas.
"""

import argparse
from fractions import Fraction as F
import itertools
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback


COUNTERS = {
    "dot_products": 0,
    "matrix_vector_products": 0,
    "matrix_matrix_products": 0,
    "norm_evaluations": 0,
    "linear_system_calls_total": 0,
    "baseline_state_solves": 0,
    "baseline_direction_solves": 0,
    "joint_small_solves": 0,
    "alternative_order_solves": 0,
    "negative_order_solves": 0,
    "cached_inverse_column_solves": 0,
    "reference_matrix_solves": 0,
    "rank_one_state_evaluations": 0,
    "joint_state_evaluations": 0,
    "full_affine_map_evaluations": 0,
    "inverse_update_evaluations": 0,
    "parameter_map_evaluations": 0,
    "weighted_quadratic_evaluations": 0,
    "raw_parameter_objective_evaluations": 0,
    "raw_parameter_derivative_evaluations": 0,
    "stationarity_polynomial_evaluations": 0,
    "projection_optimizations": 0,
    "psd_validations": 0,
    "protection_intersections": 0,
    "state_penalty_coefficient_evaluations": 0,
    "expected_rejection_checks": 0,
}
ASSERTIONS = 0
WRITTEN_BYTES = 0
OUTPUT_LIMIT = 4194304


def check(condition, message):
    global ASSERTIONS
    ASSERTIONS += 1
    if not condition:
        raise AssertionError(message)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def vector(values):
    return [F(v) for v in values]


def matrix(rows):
    out = [vector(row) for row in rows]
    require(bool(out) and bool(out[0]), "empty matrix")
    require(all(len(row) == len(out[0]) for row in out), "ragged matrix")
    return out


def ident(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def transpose(a):
    return [list(row) for row in zip(*a)]


def addv(a, b):
    require(len(a) == len(b), "vector dimensions")
    return [x + y for x, y in zip(a, b)]


def subv(a, b):
    require(len(a) == len(b), "vector dimensions")
    return [x - y for x, y in zip(a, b)]


def dot(a, b):
    require(len(a) == len(b), "dot dimensions")
    COUNTERS["dot_products"] += 1
    return sum((x * y for x, y in zip(a, b)), F(0))


def mv(a, x):
    require(all(len(row) == len(x) for row in a), "matvec dimensions")
    COUNTERS["matrix_vector_products"] += 1
    return [dot(row, x) for row in a]


def mm(a, b):
    require(len(a[0]) == len(b), "matmul dimensions")
    COUNTERS["matrix_matrix_products"] += 1
    bt = transpose(b)
    return [[dot(row, col) for col in bt] for row in a]


def m_matrix(a):
    n = len(a)
    require(all(len(row) == n for row in a), "square A")
    return [[F(i == j) - a[i][j] for j in range(n)] for i in range(n)]


def count_solve(purpose):
    require(purpose in COUNTERS and purpose.endswith("_solves"), "solve purpose")
    COUNTERS["linear_system_calls_total"] += 1
    COUNTERS[purpose] += 1


def solve_forward(a, rhs, purpose):
    """Candidate path: forward elimination, then back substitution."""
    count_solve(purpose)
    n = len(a)
    require(n == len(rhs) and all(len(row) == n for row in a), "square solve")
    work = [row[:] for row in a]
    b = rhs[:]
    for k in range(n):
        pivot = next((i for i in range(k, n) if work[i][k]), None)
        require(pivot is not None, "singular system")
        work[k], work[pivot] = work[pivot], work[k]
        b[k], b[pivot] = b[pivot], b[k]
        for i in range(k + 1, n):
            if not work[i][k]:
                continue
            factor = work[i][k] / work[k][k]
            for j in range(k, n):
                work[i][j] -= factor * work[k][j]
            b[i] -= factor * b[k]
    x = [F(0)] * n
    for i in range(n - 1, -1, -1):
        x[i] = (b[i] - sum((work[i][j] * x[j] for j in range(i + 1, n)), F(0))) / work[i][i]
    return x


def solve_reference_gauss_jordan(a, rhs):
    """Independent changed-matrix reference: normalize and eliminate all rows."""
    count_solve("reference_matrix_solves")
    n = len(a)
    require(n == len(rhs) and all(len(row) == n for row in a), "reference dimensions")
    aug = [a[i][:] + [rhs[i]] for i in range(n)]
    for col in range(n):
        found = None
        for row in range(col, n):
            if aug[row][col] != 0:
                found = row
                break
        require(found is not None, "singular reference")
        aug[col], aug[found] = aug[found], aug[col]
        pivot = aug[col][col]
        aug[col] = [entry / pivot for entry in aug[col]]
        for row in range(n):
            if row == col:
                continue
            multiplier = aug[row][col]
            if multiplier != 0:
                aug[row] = [
                    aug[row][j] - multiplier * aug[col][j] for j in range(n + 1)
                ]
    return [aug[i][-1] for i in range(n)]



def vector_inf(x):
    COUNTERS["norm_evaluations"] += 1
    return max((abs(v) for v in x), default=F(0))


def vector_one(x):
    COUNTERS["norm_evaluations"] += 1
    return sum((abs(v) for v in x), F(0))


def matrix_inf(a):
    COUNTERS["norm_evaluations"] += 1
    return max(sum((abs(v) for v in row), F(0)) for row in a)


def outer(u, v):
    return [[ui * vj for vj in v] for ui in u]


def changed_matrix(a, u, v, t):
    require(len(a) == len(u) == len(v), "rank-one dimensions")
    return [[a[i][j] + t * u[i] * v[j] for j in range(len(a))] for i in range(len(a))]


def full_affine(a, x, b):
    COUNTERS["full_affine_map_evaluations"] += 1
    return addv(mv(a, x), b)


def prepare_direction(a, u, v):
    m = m_matrix(a)
    require(len(u) == len(v) == len(a), "direction dimensions")
    p = solve_forward(m, u, "baseline_direction_solves")
    return {"A": a, "M0": m, "u": u, "v": v, "p": p, "alpha": dot(v, p)}


def response(direction, b, c):
    x0 = solve_forward(direction["M0"], b, "baseline_state_solves")
    beta = dot(direction["v"], x0)
    cp = mv(c, direction["p"])
    return {"x0": x0, "beta": beta, "C": c, "d": [beta * x for x in cp], "y0": mv(c, x0)}


def z_map(alpha, t):
    COUNTERS["parameter_map_evaluations"] += 1
    denominator = 1 - alpha * t
    require(denominator != 0, "rank-one pole")
    return t / denominator


def t_map(alpha, z):
    COUNTERS["parameter_map_evaluations"] += 1
    denominator = 1 + alpha * z
    require(denominator != 0, "inverse response pole")
    return z / denominator


def rank_state(direction, resp, t):
    COUNTERS["rank_one_state_evaluations"] += 1
    z = z_map(direction["alpha"], t)
    return addv(resp["x0"], [resp["beta"] * z * value for value in direction["p"]])


def stable_interval(direction, q, q_bar, parameter_interval):
    require(matrix_inf(direction["A"]) <= q < q_bar < 1, "fixed contraction bounds")
    lo, hi = parameter_interval
    require(lo <= 0 <= hi, "finite interval must contain zero")
    ell = vector_inf(direction["u"]) * vector_one(direction["v"])
    if ell == 0:
        return {"I": (lo, hi), "J": (lo, hi), "ell": ell, "gamma": None,
                "q": q, "q_bar": q_bar, "denominator_lower": F(1)}
    gamma = (q_bar - q) / ell
    require(-gamma <= lo <= hi <= gamma, "interval exceeds sufficient budget")
    j = (z_map(direction["alpha"], lo), z_map(direction["alpha"], hi))
    return {"I": (lo, hi), "J": j, "ell": ell, "gamma": gamma,
            "q": q, "q_bar": q_bar, "denominator_lower": (1 - q_bar) / (1 - q)}


def admit_parameter(direction, contract, t):
    lo, hi = contract["I"]
    require(lo <= t <= hi, "parameter outside frozen interval")
    require(contract["q"] + abs(t) * contract["ell"] <= contract["q_bar"], "stable budget")
    require(1 - direction["alpha"] * t >= contract["denominator_lower"] > 0, "positive denominator")
    return True


def expect_rejection(call, message):
    COUNTERS["expected_rejection_checks"] += 1
    try:
        call()
    except ValueError as exc:
        return str(exc)
    raise AssertionError("expected rejection missing: " + message)


def psd(w):
    COUNTERS["psd_validations"] += 1
    n = len(w)
    require(all(len(row) == n for row in w), "square output weight")
    if any(w[i][j] != w[j][i] for i in range(n) for j in range(n)):
        return False
    a = [row[:] for row in w]
    for k in range(n):
        if a[k][k] < 0:
            return False
        if a[k][k] == 0:
            if any(a[k][j] != 0 for j in range(k + 1, n)):
                return False
            continue
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                a[i][j] -= a[i][k] * a[k][j] / a[k][k]
    return True


def weighted_coefficients(d, e, w):
    require(psd(w), "W must be symmetric positive semidefinite")
    return dot(d, mv(w, d)), dot(d, mv(w, e))


def project_coefficients(curvature, linear, lam, interval):
    COUNTERS["projection_optimizations"] += 1
    require(curvature >= 0 and lam >= 0, "nonnegative quadratic curvature")
    lo, hi = interval
    require(lo <= 0 <= hi, "feasible response interval")
    h = curvature + lam
    if h == 0:
        require(linear == 0, "constant quadratic has nonzero linear term")
        return F(0)
    free = linear / h
    return min(hi, max(lo, free))


def weighted_objective(d, e, w, lam, z):
    COUNTERS["weighted_quadratic_evaluations"] += 1
    require(len(d) == len(e) and lam >= 0, "quadratic objective inputs")
    residual = [value * z - target for value, target in zip(d, e)]
    return (dot(residual, mv(w, residual)) + lam * z * z) / 2


def protect_interval(interval, d, epsilon):
    COUNTERS["protection_intersections"] += 1
    require(epsilon >= 0, "negative protection tolerance")
    lo, hi = interval
    require(lo <= 0 <= hi, "input protection interval contains zero")
    # Fixed controls explicitly choose the output infinity norm.
    magnitude = vector_inf(d)
    if magnitude == 0:
        return lo, hi
    radius = epsilon / magnitude
    result = max(lo, -radius), min(hi, radius)
    require(result[0] <= 0 <= result[1], "nonempty protected interval")
    return result


def state_cost_lambda(eta, direction, resp):
    COUNTERS["state_penalty_coefficient_evaluations"] += 1
    require(eta >= 0, "negative state-change penalty")
    return eta * resp["beta"] ** 2 * dot(direction["p"], direction["p"])


def reference_state(a, b):
    return solve_reference_gauss_jordan(m_matrix(a), b)


def joint_state(a, b, u_columns, v_columns, parameters):
    COUNTERS["joint_state_evaluations"] += 1
    require(len(u_columns) == len(v_columns) == len(parameters), "joint direction count")
    base = solve_forward(m_matrix(a), b, "baseline_state_solves")
    p_columns = [
        solve_forward(m_matrix(a), u, "baseline_direction_solves") for u in u_columns
    ]
    p = transpose(p_columns)
    vt = [col[:] for col in v_columns]
    interaction = mm(vt, p)
    s = mv(vt, base)
    k = len(parameters)
    small = [[F(i == j) - parameters[i] * interaction[i][j] for j in range(k)] for i in range(k)]
    coefficients = solve_forward(small, [parameters[i] * s[i] for i in range(k)], "joint_small_solves")
    return {"x0": base, "P": p, "M": interaction, "s": s, "a": coefficients,
            "x": addv(base, mv(p, coefficients))}


def joint_changed(a, u_columns, v_columns, parameters):
    out = [row[:] for row in a]
    for u, v, t in zip(u_columns, v_columns, parameters):
        out = changed_matrix(out, u, v, t)
    return out


def cached_inverse(a):
    n = len(a)
    columns = [
        solve_forward(m_matrix(a), [F(i == j) for i in range(n)], "cached_inverse_column_solves")
        for j in range(n)
    ]
    return transpose(columns)


def reference_inverse(a):
    n = len(a)
    columns = [reference_state(a, [F(i == j) for i in range(n)]) for j in range(n)]
    return transpose(columns)


def checked_inverse_update(cached_a, cached_r, requested_a, u, v, t):
    require(cached_a == requested_a, "base matrix identity mismatch")
    require(mm(m_matrix(cached_a), cached_r) == ident(len(cached_a)), "cached inverse residual mismatch")
    COUNTERS["inverse_update_evaluations"] += 1
    p = mv(cached_r, u)
    row = mv(transpose(cached_r), v)
    z = z_map(dot(v, p), t)
    return [[cached_r[i][j] + z * p[i] * row[j] for j in range(len(cached_a))]
            for i in range(len(cached_a))]


def control_01_exact_single_direction_fixed_point():
    fixtures = [
        ("scalar", matrix([[F(1, 4)]]), vector([1]), vector([1]), vector([1]),
         (F(-1, 8), F(0), F(1, 8)), F(1, 4)),
        ("signed_two_cell", matrix([[0, F(1, 4)], [F(-1, 8), 0]]),
         vector([1, F(-1, 2)]), vector([1, 0]), vector([0, 1]),
         (F(-1, 4), F(0), F(1, 4)), F(1, 4)),
        ("signed_three_cell", matrix([[0, F(1, 8), 0], [0, 0, F(-1, 8)], [F(1, 8), 0, 0]]),
         vector([1, F(1, 2), F(-1, 4)]), vector([1, 0, F(-1, 2)]), vector([0, 1, F(1, 2)]),
         (F(-1, 8), F(0), F(1, 8)), F(1, 8)),
    ]
    records = []
    for name, a, b, u, v, parameters, q in fixtures:
        direction = prepare_direction(a, u, v)
        resp = response(direction, b, ident(len(a)))
        contract = stable_interval(direction, q, F(3, 4), (min(parameters), max(parameters)))
        points = []
        for t in parameters:
            check(admit_parameter(direction, contract, t), "single direction admission")
            actual_a = changed_matrix(a, u, v, t)
            candidate = rank_state(direction, resp, t)
            reference = reference_state(actual_a, b)
            check(candidate == reference, name + " independent changed-matrix state")
            check(full_affine(actual_a, candidate, b) == candidate, name + " fixed-point residual")
            check(t_map(direction["alpha"], z_map(direction["alpha"], t)) == t, "parameter map inverse")
            check(matrix_inf(actual_a) <= contract["q_bar"], "actual matrix norm")
            if t == 0:
                check(candidate == resp["x0"], "zero edit unchanged")
            points.append({"t": t, "candidate": candidate, "reference": reference})
        records.append({"name": name, "A": a, "b": b, "u": u, "v": v,
                        "direction": direction, "response": resp,
                        "contract": contract, "points": points})
    return records


def control_02_explicit_stability_and_positive_denominator():
    a, b, u, v = matrix([[F(1, 2)]]), vector([1]), vector([1]), vector([1])
    direction = prepare_direction(a, u, v)
    contract = stable_interval(direction, F(1, 2), F(3, 4), (F(-1, 4), F(1, 4)))
    check(direction["alpha"] == 2 and contract["gamma"] == F(1, 4), "exact stable interval")
    records = []
    zs = []
    for k in range(-4, 5):
        t = F(k, 16)
        check(admit_parameter(direction, contract, t), "inside frozen interval")
        denominator = 1 - direction["alpha"] * t
        check(denominator >= F(1, 2), "certified positive denominator")
        check(matrix_inf(changed_matrix(a, u, v, t)) <= F(3, 4), "uniform dynamic contraction")
        z = z_map(direction["alpha"], t)
        check(t_map(direction["alpha"], z) == t, "monotone branch inverse")
        zs.append(z)
        records.append({"t": t, "z": z, "denominator": denominator})
    check(all(zs[i] < zs[i + 1] for i in range(len(zs) - 1)), "z strictly ordered")
    pole_error = expect_rejection(lambda: z_map(direction["alpha"], F(1, 2)), "pole")
    singular_reference = expect_rejection(
        lambda: reference_state(changed_matrix(a, u, v, F(1, 2)), b), "singular reference"
    )
    outside = F(-3, 4)
    check(matrix_inf(changed_matrix(a, u, v, outside)) == F(1, 4), "outside interval can still be stable")
    budget_error = expect_rejection(
        lambda: admit_parameter(direction, contract, outside), "conservative interval remains binding"
    )
    return {"contract": contract, "points": records, "pole_rejection": pole_error,
            "reference_singularity_rejection": singular_reference,
            "conservative_budget_rejection": budget_error}


def control_03_weighted_quadratic_projection_optimum():
    cases = []
    direction = prepare_direction(matrix([[0, 0], [0, 0]]), vector([1, 0]), vector([0, 1]))
    resp = response(direction, vector([1, 1]), matrix([[1, 0], [2, 1]]))
    cases.append(("weighted_upper_boundary", direction, resp, vector([1, 1]),
                  matrix([[2, 1], [1, 2]]), vector([F(1, 2), F(1, 2)]),
                  F(1, 2), F(0), F(1, 2), (F(-1, 4), F(1, 4))))
    scalar = prepare_direction(matrix([[F(1, 4)]]), vector([1]), vector([1]))
    scalar_resp = response(scalar, vector([1]), matrix([[1]]))
    for target_error in (F(-2), F(0), F(1, 8), F(2)):
        cases.append(("nonlinear_parameter_map_" + str(target_error), scalar, scalar_resp,
                      vector([1]), matrix([[1]]), vector([target_error]),
                      F(1, 4), F(1, 4), F(3, 4), (F(-1, 4), F(1, 4))))
    eta = F(3, 2)
    lambda_state = state_cost_lambda(eta, scalar, scalar_resp)
    trial_t = F(1, 8)
    trial_z = z_map(scalar["alpha"], trial_t)
    state_change = subv(rank_state(scalar, scalar_resp, trial_t), scalar_resp["x0"])
    check(eta * dot(state_change, state_change) / 2 == lambda_state * trial_z * trial_z / 2,
          "state-change penalty maps exactly to response-coordinate lambda")
    negative_eta = expect_rejection(
        lambda: state_cost_lambda(F(-1), scalar, scalar_resp), "negative state penalty"
    )
    records = [{"name": "state_change_penalty_equivalence", "eta": eta,
                "lambda_state": lambda_state, "trial_t": trial_t,
                "negative_eta_rejection": negative_eta}]
    for name, direction, resp, b, w, e, lam, q, q_bar, interval in cases:
        contract = stable_interval(direction, q, q_bar, interval)
        curvature, linear = weighted_coefficients(resp["d"], e, w)
        z_star = project_coefficients(curvature, linear, lam, contract["J"])
        t_star = t_map(direction["alpha"], z_star)
        check(admit_parameter(direction, contract, t_star), "projected parameter admitted")
        h = curvature + lam
        derivative = h * z_star - linear
        lo, hi = contract["J"]
        if lo < z_star < hi:
            check(derivative == 0, "interior first order condition")
        elif z_star == lo:
            check(derivative >= 0, "lower endpoint condition")
        else:
            check(z_star == hi and derivative <= 0, "upper endpoint condition")
        if name == "weighted_upper_boundary":
            check(curvature == 14 and linear == F(9, 2), "weighted coefficients")
            check(z_star == F(1, 4), "weighted endpoint optimum")
        optimum = weighted_objective(resp["d"], e, w, lam, z_star)
        targets = addv(resp["y0"], e)
        points = []
        for i in range(9):
            t = interval[0] + (interval[1] - interval[0]) * F(i, 8)
            z = z_map(direction["alpha"], t)
            candidate_loss = weighted_objective(resp["d"], e, w, lam, z)
            reference = reference_state(
                changed_matrix(direction["A"], direction["u"], direction["v"], t), b
            )
            actual_residual = subv(mv(resp["C"], reference), targets)
            COUNTERS["weighted_quadratic_evaluations"] += 1
            reference_loss = (dot(actual_residual, mv(w, actual_residual)) + lam * z * z) / 2
            difference_identity = h * (z - z_star) ** 2 / 2 + derivative * (z - z_star)
            check(candidate_loss == reference_loss, "changed-matrix weighted objective")
            check(candidate_loss - optimum == difference_identity, "constrained completion identity")
            check(candidate_loss >= optimum, "projected minimum on fixed control points")
            points.append({"t": t, "z": z, "objective": candidate_loss})
        records.append({"name": name, "D": curvature, "H": linear, "lambda": lam,
                        "contract": contract, "z_star": z_star, "t_star": t_star,
                        "objective": optimum, "points": points})
    return records


def control_04_retention_intersection_and_zero_edit():
    a = matrix([[0, 0], [0, 0]])
    direction = prepare_direction(a, vector([1, 0]), vector([0, 1]))
    contract = stable_interval(direction, F(0), F(1, 2), (F(-1, 4), F(1, 4)))
    c, w = matrix([[1, 0]]), matrix([[1]])
    tasks = [
        (response(direction, vector([0, 1]), c), vector([F(1, 4)])),
        (response(direction, vector([1, 2]), c), vector([F(1, 2)])),
    ]
    d_total, h_total = F(0), F(0)
    for resp, e in tasks:
        d, h = weighted_coefficients(resp["d"], e, w)
        d_total += d
        h_total += h
    lam = F(1)
    z_free = project_coefficients(d_total, h_total, lam, contract["J"])
    z_wrong_duplicate_penalty = project_coefficients(d_total, h_total, 2 * lam, contract["J"])
    check(d_total == 5 and h_total == F(5, 4), "multi-input coefficients")
    check(z_free == F(5, 24), "shared lambda counted once")
    check(z_wrong_duplicate_penalty == F(5, 28) != z_free, "duplicated shared penalty changes objective")
    def total_objective(z):
        return sum((weighted_objective(resp["d"], e, w, F(0), z) for resp, e in tasks), F(0)) + lam * z * z / 2
    check(total_objective(z_free) < total_objective(z_wrong_duplicate_penalty), "true shared objective optimum")
    protected = [
        (vector([3, F(1, 2)]), F(1, 32)),
        (vector([0, -1]), F(1, 8)),
    ]
    interval = contract["J"]
    protected_records = []
    for b, epsilon in protected:
        resp = response(direction, b, c)
        interval = protect_interval(interval, resp["d"], epsilon)
        protected_records.append({"b": b, "epsilon": epsilon, "response": resp})
    check(interval == (F(-1, 16), F(1, 16)), "exact protection intersection")
    z_star = project_coefficients(d_total, h_total, lam, interval)
    t_star = t_map(direction["alpha"], z_star)
    check(z_star == F(1, 16), "protected projected optimum")
    for item in protected_records:
        x = reference_state(changed_matrix(a, direction["u"], direction["v"], t_star), item["b"])
        change = subv(mv(c, x), item["response"]["y0"])
        check(vector_inf(change) <= item["epsilon"], "independent protected output")
    strict = response(direction, vector([0, 1]), c)
    strict_interval = protect_interval(interval, strict["d"], F(0))
    check(strict_interval == (F(0), F(0)), "strict nonzero direction permits only zero")
    check(project_coefficients(d_total, h_total, lam, strict_interval) == 0, "strict protection zero edit")
    no_response = response(direction, vector([1, 0]), c)
    check(protect_interval(interval, no_response["d"], F(0)) == interval, "zero response imposes no extra restriction")
    negative_nonzero = expect_rejection(
        lambda: protect_interval(interval, strict["d"], F(-1, 100)), "negative nonzero protection"
    )
    negative_zero = expect_rejection(
        lambda: protect_interval(interval, no_response["d"], F(-1, 100)), "negative tolerance still rejects zero response"
    )
    return {"D": d_total, "H": h_total, "shared_lambda": lam, "unprotected_z": z_free,
            "wrong_duplicated_lambda_z": z_wrong_duplicate_penalty,
            "protected_interval": interval, "z_star": z_star, "t_star": t_star,
            "protection": protected_records, "strict_interval": strict_interval,
            "negative_tolerance_rejections": [negative_nonzero, negative_zero]}


def control_05_zero_observed_response():
    a = matrix([[0, 0], [0, 0]])
    standard = prepare_direction(a, vector([1, 0]), vector([0, 1]))
    zero_direction = prepare_direction(a, vector([0, 0]), vector([1, 0]))
    cases = [
        ("beta_zero", standard, vector([1, 0]), matrix([[1, 0]]), matrix([[1]]), vector([3])),
        ("Cp_zero", standard, vector([1, 1]), matrix([[0, 1]]), matrix([[1]]), vector([2])),
        ("weighted_null_direction", standard, vector([1, 1]), ident(2),
         matrix([[0, 0], [0, 1]]), vector([3, -1])),
        ("ell_zero", zero_direction, vector([1, 1]), ident(2), ident(2), vector([1, 1])),
    ]
    records = []
    for name, direction, b, c, w, e in cases:
        resp = response(direction, b, c)
        contract = stable_interval(direction, F(0), F(1, 2), (F(-1, 4), F(1, 4)))
        d, h = weighted_coefficients(resp["d"], e, w)
        check(d == 0 and h == 0, "zero weighted curvature and linear term")
        z = project_coefficients(d, h, F(0), contract["J"])
        check(z == 0 and t_map(direction["alpha"], z) == 0, "constant objective chooses zero")
        trial = F(1, 4)
        trial_z = z_map(direction["alpha"], trial)
        candidate = rank_state(direction, resp, trial)
        reference = reference_state(changed_matrix(a, direction["u"], direction["v"], trial), b)
        check(candidate == reference, "zero response independent state")
        check(weighted_objective(resp["d"], e, w, F(0), trial_z) ==
              weighted_objective(resp["d"], e, w, F(0), F(0)), "weighted objective is constant")
        observed_change = subv(mv(c, candidate), resp["y0"])
        check(observed_change == [trial_z * value for value in resp["d"]], "actual observed response")
        if name == "weighted_null_direction":
            check(observed_change != vector([0, 0]), "weighted null is not all-output zero")
        elif name == "ell_zero":
            check(contract["ell"] == 0 and candidate == resp["x0"], "zero rank direction does not change state")
        else:
            check(observed_change == vector([0]), "truly zero observed output response")
        records.append({"name": name, "d": resp["d"], "contract": contract,
                        "candidate": candidate, "observed_change": observed_change,
                        "selected_z": z})
    return records


def raw_scalar_objective(d, h, constant, lam, alpha, t):
    COUNTERS["raw_parameter_objective_evaluations"] += 1
    z = z_map(alpha, t)
    return d * z * z / 2 - h * z + constant + lam * t * t / 2


def raw_scalar_derivative(d, h, lam, alpha, t):
    COUNTERS["raw_parameter_derivative_evaluations"] += 1
    denominator = 1 - alpha * t
    require(denominator != 0, "raw derivative pole")
    z = z_map(alpha, t)
    return (d * z - h) / (denominator * denominator) + lam * t


def stationary_coefficients(d, h, lam, alpha):
    return [-lam * alpha ** 3, 3 * lam * alpha ** 2, -3 * lam * alpha,
            d + alpha * h + lam, -h]


def polynomial_value(coefficients, t):
    COUNTERS["stationarity_polynomial_evaluations"] += 1
    out = F(0)
    for coefficient in coefficients:
        out = out * t + coefficient
    return out


def polynomial_degree(coefficients):
    for i, coefficient in enumerate(coefficients):
        if coefficient != 0:
            return len(coefficients) - 1 - i
    return None


def control_06_raw_parameter_penalty_is_different():
    direction = prepare_direction(matrix([[0]]), vector([1]), vector([1]))
    resp = response(direction, vector([1]), matrix([[1]]))
    contract = stable_interval(direction, F(0), F(1, 2), (F(-1, 4), F(1, 4)))
    d, h = weighted_coefficients(resp["d"], vector([F(1, 4)]), matrix([[1]]))
    lam, alpha = F(1), direction["alpha"]
    check(d == 1 and h == F(1, 4), "raw-cost example derived from the actual response")
    z_opt = project_coefficients(d, h, lam, contract["J"])
    t_response_opt = t_map(alpha, z_opt)
    check(z_opt == F(1, 8) and t_response_opt == F(1, 9), "response-cost optimum")
    derivative = raw_scalar_derivative(d, h, lam, alpha, t_response_opt)
    check(derivative == F(-217, 4608), "response optimum not stationary for raw parameter cost")
    alternative_t = F(1, 8)
    check(admit_parameter(direction, contract, alternative_t), "alternative raw parameter admitted")
    constant = F(1, 32)
    original_cost = raw_scalar_objective(d, h, constant, lam, alpha, t_response_opt)
    alternative_cost = raw_scalar_objective(d, h, constant, lam, alpha, alternative_t)
    check(original_cost == F(145, 10368), "raw objective at response optimum")
    check(alternative_cost == F(85, 6272) < original_cost, "explicit raw objective improvement")
    coefficients = stationary_coefficients(d, h, lam, alpha)
    records = []
    for t in (F(-1, 4), F(0), F(1, 9), F(1, 8), F(1, 4)):
        derivative = raw_scalar_derivative(d, h, lam, alpha, t)
        polynomial = polynomial_value(coefficients, t)
        check(derivative * (1 - alpha * t) ** 3 == polynomial, "quartic stationary equation")
        reference = reference_state(changed_matrix(direction["A"], direction["u"], direction["v"], t), vector([1]))
        COUNTERS["raw_parameter_objective_evaluations"] += 1
        reference_cost = ((reference[0] - F(5, 4)) ** 2 + lam * t * t) / 2
        formula_cost = raw_scalar_objective(d, h, constant, lam, alpha, t)
        check(reference_cost == formula_cost, "changed-matrix raw-parameter objective")
        records.append({"t": t, "raw_gradient": derivative, "polynomial": polynomial, "objective": formula_cost})
    constant_coeffs = stationary_coefficients(F(0), F(0), F(0), F(2))
    check(polynomial_degree(constant_coeffs) is None and all(c == 0 for c in constant_coeffs), "identically zero stationary polynomial")
    check(F(0) >= contract["I"][0] and F(0) <= contract["I"][1], "constant objective may select zero")
    linear_coeffs = stationary_coefficients(d, h, lam, F(0))
    no_penalty_coeffs = stationary_coefficients(d, h, F(0), alpha)
    check(polynomial_degree(coefficients) == 4, "genuine quartic case")
    check(polynomial_degree(linear_coeffs) == 1 and polynomial_degree(no_penalty_coeffs) == 1, "true lowered degrees")
    return {"response_z": z_opt, "response_t": t_response_opt,
            "raw_cost_at_response_optimum": original_cost, "better_raw_t": alternative_t,
            "better_raw_cost": alternative_cost, "coefficients": coefficients,
            "constant_coefficients": constant_coeffs, "constant_choice_t": F(0),
            "records": records, "quartic_root_solver_executed": False}


def squared_output_loss(y, target):
    COUNTERS["weighted_quadratic_evaluations"] += 1
    residual = subv(y, target)
    return dot(residual, residual) / 2


def control_07_concurrent_interference_and_joint_solution():
    a, b = matrix([[0, 0], [0, 0]]), vector([1, 1])
    e1, e2 = vector([1, 0]), vector([0, 1])
    u_columns, v_columns = [e1, e2], [e2, e1]
    target = vector([F(5, 4), F(5, 4)])
    independent_prediction = b[:]
    independent_parameters = []
    for u, v in zip(u_columns, v_columns):
        direction = prepare_direction(a, u, v)
        resp = response(direction, b, ident(2))
        contract = stable_interval(direction, F(0), F(1, 2), (F(-1, 4), F(1, 4)))
        d, h = weighted_coefficients(resp["d"], subv(target, resp["y0"]), ident(2))
        z = project_coefficients(d, h, F(0), contract["J"])
        t = t_map(direction["alpha"], z)
        independent_parameters.append(t)
        independent_prediction = addv(independent_prediction, subv(rank_state(direction, resp, t), resp["x0"]))
    check(independent_parameters == vector([F(1, 4), F(1, 4)]), "independent opposite-edge optima")
    joint = joint_state(a, b, u_columns, v_columns, independent_parameters)
    actual_a = joint_changed(a, u_columns, v_columns, independent_parameters)
    reference = reference_state(actual_a, b)
    check(joint["M"] == matrix([[0, 1], [1, 0]]), "off-diagonal interaction")
    check(joint["x"] == reference == vector([F(4, 3), F(4, 3)]), "joint fixed point")
    check(independent_prediction == target, "independent predicted target")
    check(subv(reference, independent_prediction) == vector([F(1, 12), F(1, 12)]), "stable response interference")
    check(matrix_inf(actual_a) == F(1, 4) and sum(independent_parameters) == F(1, 2), "both actual norm and sufficient joint budget")
    corrected = joint_state(a, b, u_columns, v_columns, vector([F(1, 5), F(1, 5)]))
    check(corrected["x"] == target, "feasible joint correction hits target")
    check(squared_output_loss(corrected["x"], target) == 0, "zero joint target loss")

    diagonal_v = [e1, e2]
    c, scalar_target = matrix([[1, 1]]), vector([F(9, 4)])
    parameters = []
    predicted = b[:]
    for u, v in zip(u_columns, diagonal_v):
        direction = prepare_direction(a, u, v)
        resp = response(direction, b, c)
        contract = stable_interval(direction, F(0), F(1, 2), (F(-1, 4), F(1, 4)))
        d, h = weighted_coefficients(resp["d"], subv(scalar_target, resp["y0"]), matrix([[1]]))
        z = project_coefficients(d, h, F(0), contract["J"])
        t = t_map(direction["alpha"], z)
        parameters.append(t)
        predicted = addv(predicted, subv(rank_state(direction, resp, t), resp["x0"]))
    diagonal_joint = joint_state(a, b, u_columns, diagonal_v, parameters)
    diagonal_ref = reference_state(joint_changed(a, u_columns, diagonal_v, parameters), b)
    check(diagonal_joint["M"] == ident(2), "state response interaction matrix diagonal")
    check(parameters == vector([F(1, 5), F(1, 5)]), "separate shared-target optima")
    check(predicted == diagonal_joint["x"] == diagonal_ref, "response superposition is correct")
    y_bad = mv(c, diagonal_ref)
    loss_bad = squared_output_loss(y_bad, scalar_target)
    check(y_bad == vector([F(5, 2)]) and loss_bad == F(1, 32), "shared target remains coupled")
    joint_parameters = vector([F(1, 9), F(1, 9)])
    joint_target = joint_state(a, b, u_columns, diagonal_v, joint_parameters)
    y_good = mv(c, joint_target["x"])
    check(y_good == scalar_target and squared_output_loss(y_good, scalar_target) == 0, "joint objective improvement despite diagonal M")
    check(sum(parameters) <= F(1, 2) and sum(joint_parameters) <= F(1, 2), "counterexample respects joint budget")
    return {
        "response_interference": {"independent_t": independent_parameters,
            "independent_prediction": independent_prediction, "joint": joint,
            "reference": reference, "corrected_joint": corrected},
        "objective_interference_with_diagonal_M": {"independent_t": parameters,
            "correctly_superposed_state": predicted, "joint": diagonal_joint,
            "output": y_bad, "objective": loss_bad, "better_t": joint_parameters,
            "better_joint": joint_target, "better_output": y_good},
    }


def control_08_decoupled_directions_and_zero_diagonal_entry():
    a, b = matrix([[0, 0, 0], [0, 0, 0], [0, 0, 0]]), vector([1, 2, 3])
    columns = [vector([1, 0, 0]), vector([0, 1, 0])]
    prepared = [prepare_direction(a, u, v) for u, v in zip(columns, columns)]
    responses = [response(direction, b, ident(3)) for direction in prepared]
    records = []
    parameter_sets = [vector([0, 0]), vector([F(1, 4), 0]),
                      vector([0, F(1, 4)]), vector([F(1, 4), F(-1, 4)])]
    for parameters in parameter_sets:
        result = joint_state(a, b, columns, columns, parameters)
        reference = reference_state(joint_changed(a, columns, columns, parameters), b)
        independent = b[:]
        for direction, resp, t in zip(prepared, responses, parameters):
            independent = addv(independent, subv(rank_state(direction, resp, t), resp["x0"]))
        check(result["M"] == ident(2), "diagonal interaction for response decomposition")
        check(result["x"] == reference == independent, "exact response sum with zero and signed updates")
        check(full_affine(joint_changed(a, columns, columns, parameters), result["x"], b) == result["x"], "joint residual")
        records.append({"parameters": parameters, "joint": result, "reference": reference})

    coupled_a, coupled_b = matrix([[0, 0], [0, 0]]), vector([1, 2])
    u_columns = [vector([1, 0]), vector([0, 1])]
    v_columns = [vector([0, 1]), vector([1, 0])]
    order_records = []
    for parameters in (vector([F(1, 4), 0]), vector([F(1, 4), F(1, 8)])):
        result = joint_state(coupled_a, coupled_b, u_columns, v_columns, parameters)
        changed = joint_changed(coupled_a, u_columns, v_columns, parameters)
        reference = reference_state(changed, coupled_b)
        check(result["x"] == reference, "noncommuting D and M with singular D allowed")
        interaction, s = result["M"], result["s"]
        # Valid push-through alternative: D (I-MD)^-1 s.
        alternative_matrix = [
            [F(i == j) - interaction[i][j] * parameters[j] for j in range(2)]
            for i in range(2)
        ]
        intermediate = solve_forward(alternative_matrix, s, "alternative_order_solves")
        alternative_coefficients = [parameters[i] * intermediate[i] for i in range(2)]
        check(alternative_coefficients == result["a"], "valid push-through identity")
        # Deliberately wrong order, distinct from the valid alternative above.
        wrong_coefficients = solve_forward(
            alternative_matrix, [parameters[i] * s[i] for i in range(2)], "negative_order_solves"
        )
        wrong_state = addv(result["x0"], mv(result["P"], wrong_coefficients))
        check(wrong_state != reference, "incorrect order is distinguishable")
        if parameters[1] == 0:
            check(reference == vector([F(3, 2), 2]), "zero diagonal entry exact state")
        else:
            check(reference == vector([F(48, 31), F(68, 31)]), "unequal joint edits exact state")
        order_records.append({"parameters": parameters, "joint": result,
                              "reference": reference, "valid_alternative_a": alternative_coefficients,
                              "deliberately_wrong_order_state": wrong_state})
    return {"diagonal_response_cases": records, "noncommuting_order_cases": order_records,
            "no_inverse_of_D_was_used": True}


def control_09_same_base_rank_one_inverse_update():
    a = matrix([[F(1, 4), F(1, 8)], [F(-1, 8), F(1, 4)]])
    u1, v1, t1 = vector([1, 0]), vector([0, 1]), F(1, 8)
    r0 = cached_inverse(a)
    check(mm(m_matrix(a), r0) == ident(2) and mm(r0, m_matrix(a)) == ident(2), "initial cached inverse")
    r1 = checked_inverse_update(a, r0, a, u1, v1, t1)
    a1 = changed_matrix(a, u1, v1, t1)
    reference1 = reference_inverse(a1)
    check(r1 == reference1, "first inverse update independent reference")
    check(mm(m_matrix(a1), r1) == ident(2) and mm(r1, m_matrix(a1)) == ident(2), "two-sided updated inverse")
    u2, v2, t2 = vector([0, 1]), vector([1, 0]), F(-1, 16)
    stale_identity = expect_rejection(
        lambda: checked_inverse_update(a, r0, a1, u2, v2, t2), "stale base identity"
    )
    stale_values = expect_rejection(
        lambda: checked_inverse_update(a1, r0, a1, u2, v2, t2), "stale inverse with relabeled base"
    )
    r2 = checked_inverse_update(a1, r1, a1, u2, v2, t2)
    a2 = changed_matrix(a1, u2, v2, t2)
    reference2 = reference_inverse(a2)
    check(r2 == reference2, "serial update recomputed on the adopted mathematical base")
    check(mm(m_matrix(a2), r2) == ident(2) and mm(r2, m_matrix(a2)) == ident(2), "serial two-sided inverse")
    check(matrix_inf(a) < 1 and matrix_inf(a1) < 1 and matrix_inf(a2) < 1, "all exact matrices stable")
    return {"A0": a, "R0": r0, "A1": a1, "R1": r1, "A2": a2, "R2": r2,
            "reference_R1": reference1, "reference_R2": reference2,
            "stale_rejections": [stale_identity, stale_values],
            "scope": "synthetic exact matrix identity and residual only; no owner, encoder, authority, or live provenance qualification"}


CONTROLS = (
    control_01_exact_single_direction_fixed_point,
    control_02_explicit_stability_and_positive_denominator,
    control_03_weighted_quadratic_projection_optimum,
    control_04_retention_intersection_and_zero_edit,
    control_05_zero_observed_response,
    control_06_raw_parameter_penalty_is_different,
    control_07_concurrent_interference_and_joint_solution,
    control_08_decoupled_directions_and_zero_diagonal_entry,
    control_09_same_base_rank_one_inverse_update,
)


def encode(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def write_new(path, value):
    global WRITTEN_BYTES
    body = (json.dumps(encode(value), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    require(WRITTEN_BYTES + len(body) <= OUTPUT_LIMIT, "aggregate output budget")
    with path.open("xb") as handle:
        handle.write(body)
    WRITTEN_BYTES += len(body)


def file_identity(path):
    body = path.read_bytes()
    return {"path": path.name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def timeout_handler(_signal, _frame):
    raise TimeoutError("frozen wall-time limit reached")


def apply_limits():
    require(sys.platform.startswith("linux"), "frozen numerical run profile is Linux")
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(30)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    source_names = ("fraction_controls.py", "THEORY_ZH.md", "PROTOCOL.json")
    before = [file_identity(root / name) for name in source_names]
    protocol = json.loads((root / "PROTOCOL.json").read_text(encoding="utf-8"))
    require(protocol["schema"] == "hepta.operator-rank-one.functional-protocol.v1", "protocol schema")
    require(protocol["maximum_execution_attempts"] == 1 and not protocol["automatic_retry"], "single planned run")
    require(protocol["maximum_cpu_seconds"] == 20 and protocol["maximum_wall_seconds"] == 30, "fixed time limits")
    require(protocol["maximum_address_space_bytes"] == 536870912 and protocol["maximum_output_bytes"] == OUTPUT_LIMIT, "fixed memory and output limits")
    expected_names = [fn.__name__.split("_", 2)[2] for fn in CONTROLS]
    require(expected_names == protocol["planned_groups"] and len(CONTROLS) == 9, "frozen group identity")
    require(all(value == 0 for value in COUNTERS.values()) and ASSERTIONS == 0, "new control process")
    start_cpu, start_wall = time.process_time_ns(), time.monotonic_ns()
    write_new(output / "STARTED.json", {
        "schema": "hepta.operator-rank-one.execution-start.v1",
        "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "pid": os.getpid(), "python": sys.version, "sources_before": before,
        "planned_groups": expected_names, "actual_execution_attempt": 1,
        "automatic_retry": False, "model_calls": 0, "real_users": 0,
        "training_runs": 0, "native_compilations": 0, "network_calls": 0,
    })
    records = []
    execution_error = None
    try:
        apply_limits()
        for index, control in enumerate(CONTROLS, 1):
            counts_before = dict(COUNTERS)
            assertions_before = ASSERTIONS
            cpu, wall = time.process_time_ns(), time.monotonic_ns()
            try:
                details = control()
                record = {"group": index, "name": control.__name__, "passed": True, "details": details}
            except Exception as exc:
                record = {"group": index, "name": control.__name__, "passed": False,
                          "error": repr(exc), "traceback": traceback.format_exc()}
            record["assertions"] = ASSERTIONS - assertions_before
            record["actual_counts"] = {key: COUNTERS[key] - counts_before[key] for key in COUNTERS}
            record["cpu_ns"] = time.process_time_ns() - cpu
            record["wall_ns"] = time.monotonic_ns() - wall
            records.append(record)
            write_new(output / ("group_%02d.json" % index), record)
            if not record["passed"]:
                break
    except Exception as exc:
        execution_error = {"error": repr(exc), "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
    after = [file_identity(root / name) for name in source_names]
    passed = (
        execution_error is None and len(records) == len(CONTROLS)
        and all(record["passed"] for record in records) and before == after
    )
    result = {
        "schema": "hepta.operator-rank-one.fraction-results.v1",
        "passed": passed, "groups_planned": len(CONTROLS), "groups_attempted": len(records),
        "groups_passed": sum(record["passed"] for record in records),
        "assertions": ASSERTIONS, "actual_counts": dict(COUNTERS),
        "counts_are_semantic_calls_not_machine_instruction_counts": True,
        "solve_call_counts_include_expected_singularity_rejection": True,
        "cpu_ns": time.process_time_ns() - start_cpu,
        "wall_ns": time.monotonic_ns() - start_wall,
        "maxrss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "maxrss_unit": "KiB on required Linux profile",
        "sources_before": before, "sources_after": after, "sources_unchanged": before == after,
        "execution_error": execution_error, "groups": records,
        "model_calls": 0, "real_users": 0, "training_runs": 0,
        "native_compilations": 0, "network_calls": 0, "quartic_root_solver_runs": 0,
        "owner_mutations": 0, "production_adoption": False,
        "automatic_retry": False,
    }
    write_new(output / "RESULTS.json", result)
    print(json.dumps({
        "passed": passed, "groups_attempted": len(records),
        "groups_passed": result["groups_passed"], "assertions": ASSERTIONS,
        "actual_counts": COUNTERS, "result": str(output / "RESULTS.json"),
        "aggregate_output_bytes": WRITTEN_BYTES,
    }, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
