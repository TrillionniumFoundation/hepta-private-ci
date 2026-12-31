"""Source-only exact controls for fixed affine circuit parameter editing.

Do not execute before the root's independent review. No model, user trace,
external optimizer, network operation, subprocess, or native tool is imported.
The future run counts its actual synthetic maps and linear solves explicitly.
"""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback


COUNTERS = {
    "affine_operator_evaluations": 0,
    "state_coordinates_updated": 0,
    "neumann_rounds": 0,
    "quantized_affine_rounds": 0,
    "synthetic_nonzero_edge_scalar_contributions": 0,
    "matrix_vector_products": 0,
    "linear_system_calls_total": 0,
    "state_equation_solves": 0,
    "sensitivity_column_solves": 0,
    "ridge_normal_solves": 0,
    "adjoint_equation_solves": 0,
    "reference_kkt_solves": 0,
    "nonlinear_operator_evaluations": 0,
    "bound_iterations": 0,
}
ASSERTIONS = 0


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
    return sum((x * y for x, y in zip(a, b)), F(0))


def mv(a, x):
    require(all(len(row) == len(x) for row in a), "matvec dimensions")
    COUNTERS["matrix_vector_products"] += 1
    return [dot(row, x) for row in a]


def mm(a, b):
    require(len(a[0]) == len(b), "matmul dimensions")
    bt = transpose(b)
    return [[dot(row, col) for col in bt] for row in a]


def m_matrix(a):
    n = len(a)
    require(all(len(row) == n for row in a), "square A")
    return [[F(i == j) - a[i][j] for j in range(n)] for i in range(n)]


def weighted_inf(x, u):
    require(len(x) == len(u) and all(t > 0 for t in u), "weighted norm")
    return max((abs(xi) / ui for xi, ui in zip(x, u)), default=F(0))


def dual_weighted_one(x, u):
    require(len(x) == len(u) and all(t > 0 for t in u), "dual norm")
    return sum((abs(xi) * ui for xi, ui in zip(x, u)), F(0))


def induced_weighted_inf(a, u):
    require(len(a) == len(u) and all(ui > 0 for ui in u), "operator weights")
    require(all(len(row) == len(u) for row in a), "operator dimensions")
    return max(
        sum((abs(v) * uj for v, uj in zip(row, u)), F(0)) / u[i]
        for i, row in enumerate(a)
    )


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


def solve_spd_ldl(a, rhs):
    """Candidate edit solve: exact LDL, rejecting nonpositive pivots."""
    count_solve("ridge_normal_solves")
    n = len(a)
    require(n == len(rhs), "LDL dimensions")
    require(all(a[i][j] == a[j][i] for i in range(n) for j in range(n)), "LDL symmetry")
    lower = ident(n)
    diagonal = [F(0)] * n
    for i in range(n):
        diagonal[i] = a[i][i] - sum(
            (lower[i][k] ** 2 * diagonal[k] for k in range(i)), F(0)
        )
        require(diagonal[i] > 0, "LDL nonpositive pivot")
        for j in range(i + 1, n):
            lower[j][i] = (
                a[j][i] - sum(
                    (lower[j][k] * lower[i][k] * diagonal[k] for k in range(i)), F(0)
                )
            ) / diagonal[i]
    y = [F(0)] * n
    for i in range(n):
        y[i] = rhs[i] - sum((lower[i][j] * y[j] for j in range(i)), F(0))
    z = [y[i] / diagonal[i] for i in range(n)]
    x = [F(0)] * n
    for i in range(n - 1, -1, -1):
        x[i] = z[i] - sum((lower[j][i] * x[j] for j in range(i + 1, n)), F(0))
    return x


def solve_reference_gauss_jordan(a, rhs):
    """Independent reference: normalize each pivot and eliminate all rows."""
    count_solve("reference_kkt_solves")
    n = len(a)
    require(n == len(rhs) and all(len(row) == n for row in a), "KKT dimensions")
    aug = [a[i][:] + [rhs[i]] for i in range(n)]
    for col in range(n):
        found = None
        for row in range(col, n):
            if aug[row][col] != 0:
                found = row
                break
        require(found is not None, "singular KKT")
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


def affine_eval(a, x, f, phase=None):
    COUNTERS["affine_operator_evaluations"] += 1
    COUNTERS["state_coordinates_updated"] += len(x)
    if phase is not None:
        require(phase in ("neumann", "quantized"), "affine phase")
        key = "neumann_rounds" if phase == "neumann" else "quantized_affine_rounds"
        COUNTERS[key] += 1
        COUNTERS["synthetic_nonzero_edge_scalar_contributions"] += sum(
            int(value != 0) for row in a for value in row
        )
    return addv(mv(a, x), f)


def neumann(a, f, steps):
    require(isinstance(steps, int) and steps >= 0, "iteration count")
    out = [F(0)] * len(f)
    for _ in range(steps):
        out = affine_eval(a, out, f, phase="neumann")
    return out


def output_objective(c, x, r, lam, delta):
    error = subv(mv(c, x), r)
    return (dot(error, error) + lam * dot(delta, delta)) / 2


def reduced_objective(z, e, lam, delta):
    error = subv(mv(z, delta), e)
    return (dot(error, error) + lam * dot(delta, delta)) / 2


def direct_edit(a, b, u_matrix, c, r, lam):
    require(lam > 0, "lambda must be positive")
    m = m_matrix(a)
    x0 = solve_forward(m, b, "state_equation_solves")
    columns = [
        solve_forward(m, col, "sensitivity_column_solves")
        for col in transpose(u_matrix)
    ]
    sensitivity = transpose(columns)
    z = mm(c, sensitivity)
    e = subv(r, mv(c, x0))
    hessian = mm(transpose(z), z)
    for i in range(len(hessian)):
        hessian[i][i] += lam
    h = mv(transpose(z), e)
    delta = solve_spd_ldl(hessian, h)
    x = addv(x0, mv(sensitivity, delta))
    return {
        "x0": x0, "sensitivity": sensitivity, "Z": z, "e": e,
        "H": hessian, "h": h, "delta": delta, "x": x,
        "objective": output_objective(c, x, r, lam, delta),
    }


def independent_kkt(a, b, u_matrix, c, r, lam):
    n, d, p = len(a), len(u_matrix[0]), len(c)
    size = 2 * n + d
    system = [[F(0) for _ in range(size)] for _ in range(size)]
    rhs = [F(0)] * size
    for i in range(n):
        rhs[i] = sum((c[k][i] * r[k] for k in range(p)), F(0))
        for j in range(n):
            system[i][j] = sum((c[k][i] * c[k][j] for k in range(p)), F(0))
            system[i][n + d + j] = F(i == j) - a[j][i]
            system[n + d + i][j] = F(i == j) - a[i][j]
        rhs[n + d + i] = b[i]
        for j in range(d):
            system[n + d + i][n + j] = -u_matrix[i][j]
            system[n + j][n + d + i] = -u_matrix[i][j]
    for j in range(d):
        system[n + j][n + j] = lam
    solved = solve_reference_gauss_jordan(system, rhs)
    return {"x": solved[:n], "delta": solved[n:n + d], "multiplier": solved[n + d:]}


def adjoint(a, u_matrix, c, x, r, lam, delta):
    s = subv(mv(c, x), r)
    rhs = mv(transpose(c), s)
    g = solve_forward(transpose(m_matrix(a)), rhs, "adjoint_equation_solves")
    gradient = addv(mv(transpose(u_matrix), g), [lam * value for value in delta])
    return g, gradient


def two_cell_fixture():
    return (
        matrix([[0, 0], [F(1, 2), 0]]),
        vector([0, 0]), matrix([[1], [0]]), matrix([[0, 1]]),
        vector([1]), F(1, 4)
    )


def control_01_direct_vs_independent_kkt():
    fixtures = [
        ("two_cell", two_cell_fixture(), F(1, 2)),
        ("signed_three_cell", (
            matrix([[0, F(1, 4), 0], [0, 0, F(-1, 4)], [F(1, 4), 0, 0]]),
            vector([F(1, 8), F(-1, 8), F(1, 16)]),
            matrix([[1, 0], [0, 1], [F(1, 2), F(-1, 2)]]),
            matrix([[1, 0, F(1, 2)], [0, 1, 1]]),
            vector([F(3, 4), F(-1, 2)]), F(1, 3)
        ), F(1, 4)),
    ]
    records = []
    for name, fixture, q in fixtures:
        a, b, u_matrix, c, r, lam = fixture
        weights = vector([1] * len(a))
        check(induced_weighted_inf(a, weights) <= q < 1, name + " contraction")
        result = direct_edit(*fixture)
        reference = independent_kkt(*fixture)
        check(result["delta"] == reference["delta"], name + " KKT edit")
        check(result["x"] == reference["x"], name + " KKT state")
        check(mv(result["H"], result["delta"]) == result["h"], name + " normal equation")
        f = addv(b, mv(u_matrix, result["delta"]))
        check(affine_eval(a, result["x"], f) == result["x"], name + " fixed point")
        g, gradient = adjoint(a, u_matrix, c, result["x"], r, lam, result["delta"])
        check(gradient == vector([0] * len(result["delta"])), name + " stationary")
        check(g == [-value for value in reference["multiplier"]], name + " multiplier sign")
        if name == "two_cell":
            check(result["delta"] == vector([1]), "two cell exact delta")
            check(result["objective"] == F(1, 4), "two cell exact objective")
        records.append({
            "name": name, "A": a, "b": b, "U": u_matrix, "C": c,
            "r": r, "lambda": lam, "q": q,
            "candidate": result, "independent_kkt": reference, "adjoint": g,
        })
    return records


def control_02_local_zero_global_credit():
    a, b, u_matrix, c, r, lam = two_cell_fixture()
    x_zero = vector([0, 0])
    delta_zero = vector([0])
    equation_residual = subv(x_zero, affine_eval(a, x_zero, b))
    local_gradient = x_zero[0]
    check(equation_residual == vector([0, 0]), "both local equations consistent")
    check(local_gradient == 0, "independent local target x1=0 has zero gradient")
    g0, global_gradient = adjoint(a, u_matrix, c, x_zero, r, lam, delta_zero)
    check(g0 == vector([F(-1, 2), -1]), "nonzero downstream adjoint")
    check(global_gradient == vector([F(-1, 2)]), "global credit not zero")
    delta = vector([1])
    x = vector([1, F(1, 2)])
    check(affine_eval(a, x, mv(u_matrix, delta)) == x, "edited fixed point")
    g_star, stationary = adjoint(a, u_matrix, c, x, r, lam, delta)
    check(stationary == vector([0]), "regularized global optimum stationary")
    baseline = output_objective(c, x_zero, r, lam, delta_zero)
    edited = output_objective(c, x, r, lam, delta)
    check(baseline == F(1, 2) and edited == F(1, 4), "actual synthetic objective improvement")
    return {
        "local_equation_residual": equation_residual,
        "local_independent_gradient": local_gradient, "global_gradient": global_gradient,
        "adjoint_zero": g0, "adjoint_star": g_star,
        "baseline_objective": baseline, "edited_objective": edited,
        "local_and_global_targets_are_distinct": True,
    }


def control_03_reachability_and_regularization():
    a = matrix([[0, 0, 0], [F(1, 2), 0, 0], [0, F(1, 2), 0]])
    b = vector([0, 0, 0])
    u_matrix = matrix([[1], [0], [0]])
    c = matrix([[0, 1, 0], [0, 0, 1]])
    lam = F(1, 4)
    orthogonal = direct_edit(a, b, u_matrix, c, vector([1, -2]), lam)
    check(orthogonal["Z"] == matrix([[F(1, 2)], [F(1, 4)]]), "cross cell output influence")
    check(dot(transpose(orthogonal["Z"])[0], orthogonal["e"]) == 0, "unreachable orthogonal residual")
    check(orthogonal["delta"] == vector([0]), "no useful available edit direction")
    check(orthogonal["objective"] == F(5, 2), "large error despite optimal zero edit")
    reachable = direct_edit(a, b, u_matrix, c, vector([1, F(1, 2)]), lam)
    check(reachable["delta"] == vector([F(10, 9)]), "regularized reachable edit")
    check(reachable["delta"] != vector([2]), "positive lambda need not hit reachable target")
    check(mv(reachable["Z"], reachable["delta"]) != reachable["e"], "residual deliberately retained")
    return {"orthogonal_target": orthogonal, "reachable_but_regularized": reachable}


def control_04_coupling_and_completion_of_square():
    a, b, _, c, r, lam = two_cell_fixture()
    u_matrix = ident(2)
    joint = direct_edit(a, b, u_matrix, c, r, lam)
    check(joint["Z"] == matrix([[F(1, 2), 1]]), "joint output directions")
    check(joint["delta"] == vector([F(1, 3), F(2, 3)]), "coupled optimum")
    check(joint["objective"] == F(1, 12), "coupled objective")
    local = [
        solve_spd_ldl(matrix([[z * z + lam]]), vector([z * r[0]]))[0]
        for z in joint["Z"][0]
    ]
    check(local == vector([1, F(4, 5)]), "independent single coordinate optima")
    local_x = addv(joint["x0"], mv(joint["sensitivity"], local))
    local_objective = output_objective(c, local_x, r, lam, local)
    check(local_objective == F(1, 4) > joint["objective"], "independent assembly is suboptimal")
    perturbations = []
    for values in itertools.product((F(-1, 2), F(0), F(1, 2)), repeat=2):
        change = list(values)
        delta = addv(joint["delta"], change)
        x = addv(joint["x0"], mv(joint["sensitivity"], delta))
        actual_gap = output_objective(c, x, r, lam, delta) - joint["objective"]
        exact_gap = dot(change, mv(joint["H"], change)) / 2
        check(actual_gap == exact_gap, "completion of square")
        check(actual_gap >= 0 and (actual_gap == 0) == (change == vector([0, 0])), "unique minimizer")
        perturbations.append({"change": change, "objective_gap": actual_gap})
    zero = vector([0, 0])
    initial = output_objective(c, joint["x0"], r, lam, zero)
    check(initial - joint["objective"] == dot(joint["h"], joint["delta"]) / 2, "improvement identity")
    return {
        "joint": joint, "independent_local_edit": local,
        "independent_local_objective": local_objective, "perturbations": perturbations,
    }


def control_05_neumann_and_adjoint_dual_norm():
    scalar_records = []
    for q in (F(1, 2), F(3, 4), F(7, 8), F(15, 16)):
        exact = 1 / (1 - q)
        for steps in (0, 1, 2, 4, 8, 16, 32):
            partial = neumann(matrix([[q]]), vector([1]), steps)[0]
            tail = q ** steps / (1 - q)
            check(exact - partial == tail, "scalar Neumann tail is tight")
            scalar_records.append({"q": q, "steps": steps, "partial": partial, "tail": tail})
    a = matrix([[0, 1], [F(1, 8), 0]])
    weights = vector([2, 1])
    q = F(1, 2)
    at = transpose(a)
    check(induced_weighted_inf(a, weights) == q, "state weighted contraction")
    wrong = induced_weighted_inf(at, weights)
    check(wrong == 2 > q, "same weighted infinity norm is invalid for adjoint")
    rhs = vector([1, 1])
    exact_g = solve_forward(transpose(m_matrix(a)), rhs, "adjoint_equation_solves")
    adjoint_records = []
    for steps in (0, 1, 2, 4, 8, 16):
        partial = neumann(at, rhs, steps)
        error = dual_weighted_one(subv(exact_g, partial), weights)
        bound = q ** steps * dual_weighted_one(rhs, weights) / (1 - q)
        check(error <= bound, "dual weighted one tail bound")
        adjoint_records.append({"steps": steps, "error": error, "bound": bound})
    return {
        "scalar": scalar_records, "A": a, "weights": weights,
        "wrong_transpose_weighted_infinity_norm": wrong,
        "exact_adjoint": exact_g, "adjoint_dual_norm_records": adjoint_records,
    }


def control_06_approximate_edit_certificate():
    q, b, lam, target = F(3, 4), F(1, 8), F(1, 2), F(1)
    z, e = F(4), F(1, 2)
    true_delta = solve_spd_ldl(matrix([[z * z + lam]]), vector([z * e]))[0]
    check(true_delta == F(4, 33), "exact scalar global edit")
    optimum = ((z * true_delta - e) ** 2 + lam * true_delta ** 2) / 2
    records = []
    misleading_zero_residual = None
    for steps in (0, 1, 2, 4, 8):
        zhat = neumann(matrix([[q]]), vector([1]), steps)[0]
        ehat = target - b * zhat
        eps_z = q ** steps / (1 - q)
        eps_e = b * eps_z
        approximate_delta = solve_spd_ldl(
            matrix([[zhat * zhat + lam]]), vector([zhat * ehat])
        )[0]
        for perturbation in (F(0), F(1, 256)):
            delta = approximate_delta + perturbation
            tau = abs((zhat * zhat + lam) * delta - zhat * ehat)
            bound = (
                tau + (2 * abs(zhat) + eps_z) * eps_z * abs(delta)
                + abs(zhat) * eps_e + eps_z * (abs(ehat) + eps_e)
            )
            true_gradient = (z * z + lam) * delta - z * e
            parameter_error = abs(delta - true_delta)
            gap = ((z * delta - e) ** 2 + lam * delta ** 2) / 2 - optimum
            check(abs(z - zhat) <= eps_z and abs(e - ehat) <= eps_e, "input approximation bounds")
            check(abs(true_gradient) <= bound, "true gradient certificate")
            check(parameter_error <= bound / lam, "parameter distance certificate")
            check(F(0) <= gap <= bound ** 2 / (2 * lam), "unconstrained objective certificate")
            if steps == 1 and perturbation == 0:
                check(tau == 0 and true_gradient != 0, "exact approximate solve is not true optimum")
                misleading_zero_residual = {"tau": tau, "true_gradient": true_gradient, "gap": gap}
            records.append({
                "steps": steps, "Zhat": zhat, "ehat": ehat,
                "eps_Z": eps_z, "eps_e": eps_e, "delta": delta,
                "explicit_edit_perturbation": perturbation, "tau": tau,
                "B": bound, "true_gradient": true_gradient,
                "parameter_error": parameter_error, "objective_gap": gap,
            })
    check(misleading_zero_residual is not None, "counterexample retained")
    return {"true_optimum_delta": true_delta, "counterexample": misleading_zero_residual, "records": records}


def control_07_precision_and_round_budget():
    epsilon = F(1, 16)
    records = []
    for k in (1, 4, 8):
        q = 1 - F(1, 2 ** k)
        beta_half = 5 + k
        disturbance = F(1, 2 ** beta_half)
        exact_state = 1 / (1 - q)
        check(disturbance / (1 - q) == epsilon / 2, "half-budget precision")
        minimum_full = 4 + k
        admissible_bits = [
            bits for bits in range(21)
            if F(1, 2 ** bits) / (1 - q) <= epsilon
        ]
        check(min(admissible_bits) == minimum_full, "exact full-noise bit minimum")
        check(F(1, 2 ** (minimum_full - 1)) / (1 - q) > epsilon, "one fewer bit fails asymptotic gate")
        for steps in (1, 4, 16, 64):
            state = vector([0])
            for _ in range(steps):
                state = affine_eval(
                    matrix([[q]]), state, vector([1 - disturbance]), phase="quantized"
                )
            actual_error = abs(exact_state - state[0])
            bound = q ** steps * exact_state + disturbance * (1 - q ** steps) / (1 - q)
            check(actual_error == bound, "signed persistent perturbation attains finite bound")
            records.append({
                "k": k, "q": q, "steps": steps, "beta_half": beta_half,
                "actual_state": state[0], "actual_error": actual_error, "bound": bound,
            })
        if k == 8:
            check(minimum_full > 8, "eight-bit cap insufficient near criticality")
    thresholds = []
    for q in (F(1, 2), F(3, 4), F(7, 8), F(15, 16)):
        tail = 1 / (1 - q)
        steps = 0
        previous = None
        while tail > epsilon / 2:
            previous = tail
            tail *= q
            steps += 1
            COUNTERS["bound_iterations"] += 1
        check(tail <= epsilon / 2, "round budget sufficient")
        check(steps == 0 or previous > epsilon / 2, "round budget minimal in exact scalar bound")
        thresholds.append({"q": q, "minimum_steps": steps, "tail": tail, "previous_tail": previous})
    check(
        all(thresholds[i]["minimum_steps"] < thresholds[i + 1]["minimum_steps"] for i in range(3)),
        "closer to criticality requires more rounds for these fixed inputs",
    )
    return {
        "epsilon": epsilon, "updates": records, "round_thresholds": thresholds,
        "threshold_iterations_are_not_model_or_network_updates": True,
    }


def synthetic_parameter_nonlinearity(x, delta):
    COUNTERS["nonlinear_operator_evaluations"] += 1
    return x / 2 + delta + delta * delta / 4


def synthetic_state_nonlinearity(x, delta):
    COUNTERS["nonlinear_operator_evaluations"] += 1
    return x / 4 + x * x / 8 + delta


def control_08_nonlinear_finite_edit_not_optimum():
    domain = (F(-1), F(1))
    radius = F(1, 4)
    for x, delta in itertools.product(domain, (-radius, radius)):
        value = synthetic_parameter_nonlinearity(x, delta)
        check(-1 <= value <= 1, "parameter-nonlinear domain corners")
    # State derivative is exactly 1/2; parameter derivative is positive on the
    # full interval, so these corners bound the complete rectangular domain.
    check(1 - radius / 2 > 0, "parameter monotonicity across entire interval")
    delta = F(1, 9)
    lam, target = F(1, 2), F(1, 4)
    actual_x = 2 * delta + delta * delta / 2
    affine_x = 2 * delta
    check(abs(delta) <= radius, "candidate inside verified edit interval")
    check(synthetic_parameter_nonlinearity(actual_x, delta) == actual_x, "known true fixed point")
    eps_y = delta * delta / 2
    check(abs(actual_x - affine_x) == eps_y, "exact nonlinear output remainder")
    affine_obj = ((affine_x - target) ** 2 + lam * delta * delta) / 2
    actual_obj = ((actual_x - target) ** 2 + lam * delta * delta) / 2
    baseline = target * target / 2
    certificate = abs(affine_x - target) * eps_y + eps_y * eps_y / 2
    check(abs(actual_obj - affine_obj) <= certificate, "nonlinear objective absolute bound")
    check(baseline - affine_obj > certificate, "certified actual improvement")
    check(actual_obj < baseline, "actual synthetic objective improves")
    affine_derivative = (affine_x - target) * 2 + lam * delta
    actual_derivative = (actual_x - target) * (2 + delta) + lam * delta
    check(affine_derivative == 0, "affine optimum stationary")
    check(actual_derivative == F(29, 2916) > 0, "affine optimum is not nonlinear optimum")

    state_domain = (F(-1, 2), F(1, 2))
    state_radius = F(1, 8)
    for x, edit in itertools.product(state_domain, (-state_radius, state_radius)):
        value = synthetic_state_nonlinearity(x, edit)
        check(F(-1, 2) <= value <= F(1, 2), "state-nonlinear invariant rectangle")
    # The state derivative 1/4+x/4 is affine and positive on this interval.
    check(F(1, 4) + state_domain[0] / 4 == F(1, 8), "minimum state derivative")
    check(F(1, 4) + state_domain[1] / 4 == F(3, 8), "uniform contraction q")
    state_records = []
    for v in (F(-1, 8), F(-1, 16), F(0), F(1, 16), F(1, 8)):
        edit = F(3, 4) * v - v * v / 8
        check(abs(edit) <= state_radius, "state-curvature edit inside radius")
        check(synthetic_state_nonlinearity(v, edit) == v, "rational exact nonlinear state")
        linear_prediction = F(4, 3) * edit
        remainder = abs(v - linear_prediction)
        certified = F(64, 125) * edit * edit
        check(remainder == v * v / 6, "state curvature propagated exactly")
        check(remainder <= certified, "common-q second-order state remainder bound")
        state_records.append({"state": v, "delta": edit, "linear_prediction": linear_prediction,
                              "actual_remainder": remainder, "certified_remainder": certified})
    return {
        "parameter_nonlinearity": {
            "delta": delta, "actual_x": actual_x, "affine_x": affine_x,
            "eps_y": eps_y, "baseline": baseline, "affine_objective": affine_obj,
            "actual_objective": actual_obj, "objective_error_bound": certificate,
            "actual_gradient_at_affine_optimum": actual_derivative,
        },
        "state_nonlinearity": state_records,
        "only_known_synthetic_polynomials": True,
    }


CONTROLS = (
    control_01_direct_vs_independent_kkt,
    control_02_local_zero_global_credit,
    control_03_reachability_and_regularization,
    control_04_coupling_and_completion_of_square,
    control_05_neumann_and_adjoint_dual_norm,
    control_06_approximate_edit_certificate,
    control_07_precision_and_round_budget,
    control_08_nonlinear_finite_edit_not_optimum,
)

FIXED_LIMITS = {
    "cpu_soft_seconds": 20,
    "cpu_hard_seconds": 25,
    "wall_seconds": 30,
    "address_space_bytes": 536870912,
    "per_file_bytes": 4194304,
}


def encode(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def write_new(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(encode(value), handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def identity(path):
    data = path.read_bytes()
    return {"path": path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def timeout_handler(_signum, _frame):
    raise TimeoutError("frozen wall-time limit reached")


def apply_limits():
    require(sys.platform.startswith("linux"), "frozen resource profile requires Linux")
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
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
    source_root = Path(__file__).resolve().parent
    input_names = ("fraction_controls.py", "PROTOCOL.json", "CIRCUIT_DIRECT_EDIT_ZH.md")
    before = [identity(source_root / name) for name in input_names]
    protocol = json.loads((source_root / "PROTOCOL.json").read_text(encoding="utf-8"))
    require(protocol["schema"] == "hepta.circuit-direct-edit.fraction-protocol.v1", "protocol schema")
    require(protocol["groups"] == len(CONTROLS) == 8, "fixed group count")
    require(protocol["automatic_retries"] == 0 and protocol["limits"] == FIXED_LIMITS, "frozen run limits")
    require(all(v == 0 for v in COUNTERS.values()) and ASSERTIONS == 0, "new process required")
    started_cpu = time.process_time_ns()
    started_wall = time.monotonic_ns()
    started = {
        "schema": "hepta.circuit-direct-edit.execution-start.v1",
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "pid": os.getpid(), "python": sys.version,
        "sources_before": before, "groups_planned": len(CONTROLS),
        "limits": FIXED_LIMITS, "automatic_retries": 0,
        "real_users": 0, "model_runs": 0, "training_runs": 0,
        "native_compilations": 0, "network_calls": 0,
    }
    write_new(output / "STARTED.json", started)
    results = []
    execution_error = None
    try:
        apply_limits()
        for index, control in enumerate(CONTROLS, 1):
            old_counts = dict(COUNTERS)
            old_assertions = ASSERTIONS
            cpu = time.process_time_ns()
            wall = time.monotonic_ns()
            try:
                details = control()
                record = {
                    "group": index, "name": control.__name__, "passed": True,
                    "assertions": ASSERTIONS - old_assertions, "details": details,
                }
            except Exception as exc:
                record = {
                    "group": index, "name": control.__name__, "passed": False,
                    "assertions": ASSERTIONS - old_assertions,
                    "error": repr(exc), "traceback": traceback.format_exc(),
                }
            record["cpu_ns"] = time.process_time_ns() - cpu
            record["wall_ns"] = time.monotonic_ns() - wall
            record["actual_counts"] = {k: COUNTERS[k] - old_counts[k] for k in COUNTERS}
            results.append(record)
            write_new(output / ("group_%02d.json" % index), record)
            if not record["passed"]:
                break
    except Exception as exc:
        execution_error = {"error": repr(exc), "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
    after = [identity(source_root / name) for name in input_names]
    passed = (
        execution_error is None
        and len(results) == len(CONTROLS)
        and all(record["passed"] for record in results)
        and before == after
    )
    receipt = {
        "schema": "hepta.circuit-direct-edit.fraction-results.v1",
        "passed": passed, "groups_planned": len(CONTROLS),
        "groups_attempted": len(results), "groups_passed": sum(record["passed"] for record in results),
        "assertions": ASSERTIONS, "actual_counts": dict(COUNTERS),
        "cpu_ns": time.process_time_ns() - started_cpu,
        "wall_ns": time.monotonic_ns() - started_wall,
        "maxrss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "maxrss_unit": "KiB on the required Linux execution profile",
        "sources_before": before, "sources_after": after,
        "sources_unchanged": before == after, "execution_error": execution_error,
        "groups": results,
        "real_users": 0, "model_runs": 0, "training_runs": 0,
        "native_compilations": 0, "network_calls": 0,
        "synthetic_edge_contributions_are_not_measured_network_messages": True,
        "no_global_learning_or_foundation_model_claim": True,
        "automatic_retries": 0,
    }
    write_new(output / "RESULTS.json", receipt)
    print(json.dumps({
        "passed": passed, "groups_attempted": len(results),
        "groups_passed": receipt["groups_passed"], "assertions": ASSERTIONS,
        "actual_counts": COUNTERS, "result": str(output / "RESULTS.json"),
    }, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
