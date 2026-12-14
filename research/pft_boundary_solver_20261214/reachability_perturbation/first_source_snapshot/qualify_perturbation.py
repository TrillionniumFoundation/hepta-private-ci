"""Exact rational qualification for bounded finite linear-model perturbations.

This is a four-problem check of the accompanying conditional proofs. It does
not use HCSN data, estimate an LLM, or measure decentralized training speed.
"""

from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback


def matrix(rows):
    return [[F(x) for x in row] for row in rows]


def transpose(a):
    return [list(row) for row in zip(*a)]


def matmul(a, b):
    return [[sum((x * y for x, y in zip(row, col)), F(0))
             for col in zip(*b)] for row in a]


def action(a, x):
    return [sum((u * v for u, v in zip(row, x)), F(0)) for row in a]


def add(a, b):
    return [[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def sub(a, b):
    return [[x - y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def vector_add(a, b):
    return [x + y for x, y in zip(a, b)]


def vector_sub(a, b):
    return [x - y for x, y in zip(a, b)]


def scale(a, value):
    return [[value * x for x in row] for row in a]


def eye(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def norm_squared(x):
    return dot(x, x)


def sqrt_upper(value):
    """Exact root if rational; otherwise upward at denominator 2**40."""
    if value < 0:
        raise ValueError("negative square-root argument")
    p, q = value.numerator, value.denominator
    pn, qn = math.isqrt(p), math.isqrt(q)
    if pn * pn == p and qn * qn == q:
        return F(pn, qn)
    denominator = 1 << 40
    floor_scaled = math.isqrt((p * denominator * denominator) // q)
    result = F(floor_scaled, denominator)
    if result * result < value:
        result += F(1, denominator)
    if result * result < value:
        raise ArithmeticError("upward rational root invariant failed")
    return result


def vector_upper(x):
    return sqrt_upper(norm_squared(x))


def operator_upper(a):
    row = max(sum(abs(x) for x in r) for r in a)
    col = max(sum(abs(x) for x in r) for r in transpose(a))
    frobenius_squared = sum(x * x for r in a for x in r)
    return sqrt_upper(min(row * col, frobenius_squared))


def solve(a, b):
    """Exact Gaussian row reduction; None denotes an inconsistent system."""
    aug = [list(row) + [value] for row, value in zip(a, b)]
    n, width = len(a), len(a[0])
    pivot_row, columns = 0, []
    for j in range(width):
        found = next((i for i in range(pivot_row, n) if aug[i][j]), None)
        if found is None:
            continue
        aug[pivot_row], aug[found] = aug[found], aug[pivot_row]
        divisor = aug[pivot_row][j]
        aug[pivot_row] = [x / divisor for x in aug[pivot_row]]
        for i in range(n):
            if i != pivot_row and aug[i][j]:
                multiplier = aug[i][j]
                aug[i] = [x - multiplier * y for x, y in zip(aug[i], aug[pivot_row])]
        columns.append(j)
        pivot_row += 1
        if pivot_row == n:
            break
    if any(all(x == 0 for x in row[:width]) and row[-1] != 0 for row in aug):
        return None
    x = [F(0)] * width
    for i, j in enumerate(columns):
        x[j] = aug[i][-1]
    return x


def ldlt_solve(a, b):
    """Separate exact positive-definite solver for dual references."""
    n = len(a)
    lower, diagonal = eye(n), [F(0)] * n
    for j in range(n):
        diagonal[j] = a[j][j] - sum(lower[j][k] ** 2 * diagonal[k] for k in range(j))
        if diagonal[j] <= 0:
            raise ValueError("dual matrix is not positive definite")
        for i in range(j + 1, n):
            lower[i][j] = (a[i][j] - sum(lower[i][k] * lower[j][k] * diagonal[k]
                                       for k in range(j))) / diagonal[j]
    y = [F(0)] * n
    for i in range(n):
        y[i] = b[i] - sum(lower[i][j] * y[j] for j in range(i))
    x = [y[i] / diagonal[i] for i in range(n)]
    for i in reversed(range(n)):
        x[i] -= sum(lower[j][i] * x[j] for j in range(i + 1, n))
    return x


def inverse(a):
    return transpose([solve(a, column) for column in eye(len(a))])


def determinant(a):
    x = [list(row) for row in a]
    result = F(1)
    for j in range(len(x)):
        found = next((i for i in range(j, len(x)) if x[i][j]), None)
        if found is None:
            return F(0)
        if found != j:
            x[j], x[found] = x[found], x[j]
            result = -result
        pivot = x[j][j]
        result *= pivot
        for i in range(j + 1, len(x)):
            multiplier = x[i][j] / pivot
            for k in range(j + 1, len(x)):
                x[i][k] -= multiplier * x[j][k]
            x[i][j] = F(0)
    return result


def psd(a):
    if a != transpose(a):
        return False
    n = len(a)
    return all(determinant([[a[i][j] for j in indices] for i in indices]) >= 0
               for count in range(1, n + 1)
               for indices in itertools.combinations(range(n), count))


def operator_within(a, bound):
    return bound >= 0 and psd(sub(scale(eye(len(a)), bound * bound),
                                  matmul(a, transpose(a))))


def vector_within(x, bound):
    return bound >= 0 and norm_squared(x) <= bound * bound


def rank(a):
    x = [list(row) for row in a]
    used = 0
    for j in range(len(x[0])):
        found = next((i for i in range(used, len(x)) if x[i][j]), None)
        if found is None:
            continue
        x[used], x[found] = x[found], x[used]
        pivot = x[used][j]
        for i in range(used + 1, len(x)):
            multiplier = x[i][j] / pivot
            x[i] = [v - multiplier * w for v, w in zip(x[i], x[used])]
        used += 1
        if used == len(x):
            break
    return used


def rollout(a, b, c, initial, u):
    state = list(initial)
    for ak, bk, uk in zip(a, b, u):
        state = vector_add(action(ak, state), action(bk, [uk]))
    return state, action(c, state)


def design(a, b, c):
    suffix = eye(len(a[0]))
    blocks = []
    for ak, bk in reversed(list(zip(a, b))):
        blocks.append(matmul(matmul(c, suffix), bk))
        suffix = matmul(suffix, ak)
    blocks.reverse()
    return [sum((block[i] for block in blocks), []) for i in range(len(c))]


def whiten(k, cost_roots):
    return [[value / root for value, root in zip(row, cost_roots)] for row in k]


def propagation_bounds(a_hat, b_hat, alpha, beta, c, cost_roots, initial):
    count = len(a_hat)
    psi = [None] * (count + 1)
    psi[count] = c
    for k in reversed(range(count)):
        psi[k] = matmul(psi[k + 1], a_hat[k])
    q = [operator_upper(x) for x in psi]
    propagation = [F(0)] * (count + 1)
    for k in reversed(range(count)):
        propagation[k] = (propagation[k + 1] * (operator_upper(a_hat[k]) + alpha[k])
                          + q[k + 1] * alpha[k])
    slots = []
    for k in range(count):
        beta_white = beta[k] / cost_roots[k]
        b_white = scale(b_hat[k], 1 / cost_roots[k])
        slots.append(propagation[k + 1] * (operator_upper(b_white) + beta_white)
                     + q[k + 1] * beta_white)
    return dict(psi_hat=psi, psi_norm_upper=q, propagation=propagation,
                slot_error_upper=slots, epsilon=sqrt_upper(sum(x * x for x in slots)),
                eta=propagation[0] * vector_upper(initial))


def objective(f, b, s, w):
    residual = vector_sub(action(f, w), b)
    return (norm_squared(w) + dot(residual, action(s, residual))) / 2


def soft_analysis(f, f_hat, b, b_hat, sigma, epsilon, eta, offset):
    s = inverse(sigma)
    ht = add(eye(len(f[0])), matmul(matmul(transpose(f), s), f))
    hh = add(eye(len(f_hat[0])), matmul(matmul(transpose(f_hat), s), f_hat))
    rhs = action(transpose(f), action(s, b))
    rhs_hat = action(transpose(f_hat), action(s, b_hat))
    optimum = solve(ht, rhs)
    optimum_hat = solve(hh, rhs_hat)
    true_dual = action(transpose(f), ldlt_solve(add(sigma, matmul(f, transpose(f))), b))
    hat_dual = action(transpose(f_hat), ldlt_solve(add(sigma, matmul(f_hat, transpose(f_hat))), b_hat))
    candidate = vector_add(optimum_hat, offset)
    residual_hat = vector_sub(action(f_hat, candidate), b_hat)
    normal_hat = vector_add(candidate, action(transpose(f_hat), action(s, residual_hat)))
    residual = vector_sub(action(f, candidate), b)
    gradient = vector_add(candidate, action(transpose(f), action(s, residual)))
    rho = vector_upper(normal_hat)
    candidate_norm = vector_upper(candidate)
    residual_hat_norm = vector_upper(residual_hat)
    f_norm, s_norm = operator_upper(f_hat), operator_upper(s)
    d = epsilon * candidate_norm + eta
    gamma = rho + s_norm * (epsilon * residual_hat_norm + (f_norm + epsilon) * d)
    value_error = s_norm * (residual_hat_norm * d + d * d / 2)
    jt = objective(f, b, s, candidate)
    jh = objective(f_hat, b_hat, s, candidate)
    opt_value = objective(f, b, s, optimum)
    opt_hat_value = objective(f_hat, b_hat, s, optimum_hat)
    parameter_error = vector_sub(candidate, optimum)
    objective_gap = jt - opt_value
    value_difference = opt_value - opt_hat_value
    optimum_lower = max(F(0), jh - value_error - gamma * gamma / 2)
    optimum_upper = jh + value_error
    checks = {
        "true_primal_dual_equal": optimum == true_dual,
        "nominal_primal_dual_equal": optimum_hat == hat_dual,
        "true_strong_convexity_exact": psd(sub(ht, eye(len(ht)))),
        "nominal_strong_convexity_exact": psd(sub(hh, eye(len(hh)))),
        "whole_F_error_bound": operator_within(sub(f, f_hat), epsilon),
        "free_target_error_bound": vector_within(vector_sub(b, b_hat), eta),
        "true_gradient_bound": vector_within(gradient, gamma),
        "soft_parameter_bound": vector_within(parameter_error, gamma),
        "soft_quadratic_gap_identity": objective_gap == dot(parameter_error, action(ht, parameter_error)) / 2,
        "soft_true_objective_gap_bound": F(0) <= objective_gap <= gamma * gamma / 2,
        "nominal_solver_gap_bound": F(0) <= jh - opt_hat_value <= rho * rho / 2,
        "endpoint_discrepancy_bound": vector_within(vector_sub(residual, residual_hat), d),
        "actual_endpoint_residual_bound": vector_within(residual, residual_hat_norm + d),
        "candidate_objective_value_bound": abs(jt - jh) <= value_error,
        "true_optimum_value_interval": optimum_lower <= opt_value <= optimum_upper,
        "true_minus_nominal_optimum_interval": -value_error - gamma * gamma / 2 <= value_difference <= value_error + rho * rho / 2,
    }
    return dict(passed=all(checks.values()), checks=checks, candidate=candidate,
                true_optimum=optimum, nominal_optimum=optimum_hat,
                candidate_parameter_error=parameter_error,
                nominal_endpoint_residual=residual_hat, true_endpoint_residual=residual,
                nominal_normal_residual=normal_hat, true_gradient=gradient,
                bounds=dict(epsilon=epsilon, eta=eta, rho=rho, endpoint_discrepancy=d,
                            gamma=gamma, parameter_error=gamma,
                            objective_gap=gamma * gamma / 2, candidate_objective_error=value_error,
                            true_optimum_value=[optimum_lower, optimum_upper],
                            true_minus_nominal_optimum=[-value_error - gamma * gamma / 2,
                                                       value_error + rho * rho / 2]),
                values=dict(true_candidate=jt, nominal_candidate=jh, true_optimum=opt_value,
                            nominal_optimum=opt_hat_value, true_objective_gap=objective_gap))


def hard_analysis(f, f_hat, b, b_hat, epsilon, eta, sigma_hat):
    g, gh = matmul(f, transpose(f)), matmul(f_hat, transpose(f_hat))
    gap = sigma_hat - epsilon
    if gap <= 0 or not psd(sub(gh, scale(eye(len(gh)), sigma_hat * sigma_hat))):
        raise ValueError("declared full-row-rank margin is not established")
    w = action(transpose(f), ldlt_solve(g, b))
    wh = action(transpose(f_hat), ldlt_solve(gh, b_hat))
    width, output = len(f[0]), len(f)
    kkt = [eye(width)[i] + transpose(f)[i] for i in range(width)] + [row + [F(0)] * output for row in f]
    kh = [eye(width)[i] + transpose(f_hat)[i] for i in range(width)] + [row + [F(0)] * output for row in f_hat]
    kkt_solution = solve(kkt, [F(0)] * width + b)
    kh_solution = solve(kh, [F(0)] * width + b_hat)
    residual = vector_sub(b, action(f, wh))
    correction = action(transpose(f), ldlt_solve(g, residual))
    row_component = action(transpose(f), ldlt_solve(g, action(f, wh)))
    null_component = vector_sub(wh, row_component)
    difference = vector_sub(w, wh)
    whnorm = vector_upper(wh)
    residual_upper = eta + epsilon * whnorm
    bound_squared = ((residual_upper / gap) ** 2
                     + (epsilon * vector_upper(b_hat) / sigma_hat ** 2) ** 2)
    bound = sqrt_upper(bound_squared)
    energy_difference = (norm_squared(w) - norm_squared(wh)) / 2
    feasible_repair = vector_add(wh, correction)
    checks = {
        "true_sigma_lower_bound": psd(sub(g, scale(eye(len(g)), gap * gap))),
        "true_full_kkt_equal": kkt_solution is not None and kkt_solution[:width] == w,
        "nominal_full_kkt_equal": kh_solution is not None and kh_solution[:width] == wh,
        "true_hard_endpoint_exact": action(f, w) == b,
        "nominal_hard_endpoint_exact": action(f_hat, wh) == b_hat,
        "orthogonal_decomposition_exact": difference == vector_sub(correction, null_component) and dot(correction, null_component) == 0,
        "orthogonal_squared_identity": norm_squared(difference) == norm_squared(correction) + norm_squared(null_component),
        "hard_parameter_bound": norm_squared(difference) <= bound_squared,
        "hard_energy_bound": abs(energy_difference) <= whnorm * bound + bound * bound / 2,
        "true_nominal_candidate_residual_bound": vector_within(residual, residual_upper),
        "feasible_repair_exact": action(f, feasible_repair) == b,
        "repair_norm_bound": vector_within(correction, residual_upper / gap),
    }
    return dict(passed=all(checks.values()), checks=checks, true_control=w,
                nominal_control=wh, correction=correction, null_component=null_component,
                true_minus_nominal_control=difference, energy_difference=energy_difference,
                bounds=dict(nominal_sigma_lower=sigma_hat, true_sigma_lower=gap,
                            parameter_squared=bound_squared, parameter=bound,
                            energy=whnorm * bound + bound * bound / 2,
                            repair=residual_upper / gap))


def qualify_system(raw, zero=False):
    a_hat = [matrix(x) for x in raw["hat_A"]]
    b_hat = [matrix(x) for x in raw["hat_B"]]
    da = [scale(matrix(x), F(not zero)) for x in raw["delta_A"]]
    db = [scale(matrix(x), F(not zero)) for x in raw["delta_B"]]
    a, bmat = [add(x, y) for x, y in zip(a_hat, da)], [add(x, y) for x, y in zip(b_hat, db)]
    alpha = [F(x) * F(not zero) for x in raw["alpha_bound"]]
    beta = [F(x) * F(not zero) for x in raw["beta_bound"]]
    c, sigma, selector = matrix(raw["C"]), matrix(raw["Sigma"]), matrix(raw["theta_selector"])
    initial, target = list(map(F, raw["initial"])), list(map(F, raw["target"]))
    roots = list(map(F, raw["R_sqrt"]))
    offset = [F(x) * F(not zero) for x in raw["solver_offset"]]
    k, kh = design(a, bmat, c), design(a_hat, b_hat, c)
    f, fh = whiten(k, roots), whiten(kh, roots)
    free_state, free = rollout(a, bmat, c, initial, [F(0)] * len(a))
    free_state_h, free_h = rollout(a_hat, b_hat, c, initial, [F(0)] * len(a))
    target_b, target_bh = vector_sub(target, free), vector_sub(target, free_h)
    errors = propagation_bounds(a_hat, b_hat, alpha, beta, c, roots, initial)
    soft = soft_analysis(f, fh, target_b, target_bh, sigma, errors["epsilon"], errors["eta"], offset)
    hard = hard_analysis(f, fh, target_b, target_bh, errors["epsilon"], errors["eta"], F(raw["hard_sigma_lower"]))
    pulses, pulses_hat = [], []
    for j in range(len(a)):
        pulse = [F(i == j) for i in range(len(a))]
        pulses.append(vector_sub(rollout(a, bmat, c, initial, pulse)[1], free))
        pulses_hat.append(vector_sub(rollout(a_hat, b_hat, c, initial, pulse)[1], free_h))
    actual_psi = [None] * (len(a) + 1)
    actual_psi[-1] = c
    for j in reversed(range(len(a))):
        actual_psi[j] = matmul(actual_psi[j + 1], a[j])
    theta_errors = propagation_bounds(a_hat, b_hat, alpha, beta, selector, roots, initial)
    theta_f = whiten(design(a, bmat, selector), roots)
    theta_fh = whiten(design(a_hat, b_hat, selector), roots)
    candidate = soft["candidate"]
    control = [w / r for w, r in zip(candidate, roots)]
    optimal_control = [w / r for w, r in zip(soft["true_optimum"], roots)]
    state, output = rollout(a, bmat, c, initial, control)
    state_h, output_h = rollout(a_hat, b_hat, c, initial, control)
    optimum_state = rollout(a, bmat, c, initial, optimal_control)[0]
    theta_actual, theta_hat = action(selector, state), action(selector, state_h)
    theta_optimal = action(selector, optimum_state)
    theta_prediction_bound = theta_errors["eta"] + theta_errors["epsilon"] * vector_upper(candidate)
    theta_optimization_bound = (operator_upper(theta_fh) + theta_errors["epsilon"]) * soft["bounds"]["gamma"]
    control_bound = max(1 / r for r in roots) * soft["bounds"]["gamma"]
    checks = {
        "A_local_bounds": all(operator_within(x, y) for x, y in zip(da, alpha)),
        "B_local_bounds": all(operator_within(x, y) for x, y in zip(db, beta)),
        "true_design_from_independent_pulses": k == transpose(pulses),
        "nominal_design_from_independent_pulses": kh == transpose(pulses_hat),
        "noncommuting_nominal_suffix": matmul(a_hat[2], a_hat[1]) != matmul(a_hat[1], a_hat[2]),
        "all_suffix_error_bounds": all(operator_within(sub(x, y), d) for x, y, d in zip(actual_psi, errors["psi_hat"], errors["propagation"])),
        "all_whitened_slot_bounds": all(operator_within([[f[i][j]-fh[i][j]] for i in range(len(f))], errors["slot_error_upper"][j]) for j in range(len(a))),
        "rollout_actual_residual_matches_soft": vector_sub(output, target) == soft["true_endpoint_residual"],
        "rollout_nominal_residual_matches_soft": vector_sub(output_h, target) == soft["nominal_endpoint_residual"],
        "physical_control_error_bound": vector_within(vector_sub(control, optimal_control), control_bound),
        "theta_whole_operator_error_bound": operator_within(sub(theta_f, theta_fh), theta_errors["epsilon"]),
        "theta_free_error_bound": vector_within(vector_sub(action(selector, free_state), action(selector, free_state_h)), theta_errors["eta"]),
        "theta_prediction_error_bound": vector_within(vector_sub(theta_actual, theta_hat), theta_prediction_bound),
        "theta_optimizer_error_bound": vector_within(vector_sub(theta_actual, theta_optimal), theta_optimization_bound),
        "theta_total_prediction_to_optimum_bound": vector_within(vector_sub(theta_hat, theta_optimal), theta_prediction_bound + theta_optimization_bound),
        "soft_analysis_passed": soft["passed"],
        "hard_analysis_passed": hard["passed"],
    }
    if zero:
        checks["all_zero_limits_exact"] = (errors["epsilon"] == errors["eta"] == soft["bounds"]["rho"]
                                            == soft["bounds"]["gamma"] == theta_prediction_bound
                                            == theta_optimization_bound == hard["bounds"]["parameter"] == 0)
    else:
        checks["solver_residual_deliberately_nonzero"] = soft["bounds"]["rho"] > 0
        checks["model_discrepancies_deliberately_nonzero"] = f != fh and target_b != target_bh
    return dict(name="zero_uncertainty_exact_solve" if zero else "noncommuting_uncertainty",
                passed=all(checks.values()), checks=checks, true_design=k, nominal_design=kh,
                true_whitened_design=f, nominal_whitened_design=fh,
                true_free_output=free, nominal_free_output=free_h,
                true_target_residual=target_b, nominal_target_residual=target_bh,
                propagation=errors, soft=soft, hard=hard,
                theta=dict(actual_candidate=theta_actual, nominal_candidate=theta_hat,
                           true_optimum=theta_optimal, propagation=theta_errors,
                           prediction_bound=theta_prediction_bound,
                           optimizer_bound=theta_optimization_bound))


def qualify_counterexamples(delta):
    fh, f = matrix([[1, 0], [0, 0]]), matrix([[1, 0], [0, delta]])
    b = [F(0), F(1)]
    nominal, true = solve(fh, b), solve(f, b)
    checks = {
        "positive_rational_perturbation": 0 < delta < 1,
        "rank_one_perturbation": rank(sub(f, fh)) == 1,
        "nominal_rank_one_true_rank_two": rank(fh) == 1 and rank(f) == 2,
        "nominal_unreachable_true_reachable": nominal is None and true is not None,
        "true_control_exact": true == [F(0), 1 / delta],
        "perturbation_operator_norm_exact": operator_within(sub(f, fh), delta),
        "energy_exact": norm_squared(true) / 2 == 1 / (2 * delta * delta) == 2048,
    }
    jump = dict(name="rank_one_rank_jump", passed=all(checks.values()), checks=checks,
                delta=delta, nominal_matrix=fh, true_matrix=f, target=b,
                true_control=true, true_energy=norm_squared(true) / 2)
    fh, f = matrix([[1], [0]]), matrix([[1], [delta]])
    b = [F(1), F(0)]
    soft = soft_analysis(f, fh, b, b, eye(2), delta, F(0), [F(0)])
    checks = {
        "both_rank_one": rank(fh) == rank(f) == 1,
        "rank_one_perturbation": rank(sub(f, fh)) == 1,
        "nominal_reachable_true_unreachable": solve(fh, b) == [F(1)] and solve(f, b) is None,
        "nonzero_singular_values_at_least_one": matmul(transpose(fh), fh)[0][0] >= 1 and matmul(transpose(f), f)[0][0] >= 1,
        "true_soft_formula_exact": soft["true_optimum"] == [1 / (2 + delta * delta)],
        "nominal_soft_formula_exact": soft["nominal_optimum"] == [F(1, 2)],
        "rank_free_soft_bounds_pass": soft["passed"],
    }
    rotation = dict(name="fixed_rank_range_rotation", passed=all(checks.values()), checks=checks,
                    delta=delta, nominal_matrix=fh, true_matrix=f, target=b, soft=soft)
    return jump, rotation


def main():
    started, cpu = time.perf_counter(), time.process_time()
    directory = Path(__file__).resolve().parent
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else directory / "results.first.json"
    if output.exists():
        raise RuntimeError("refusing to overwrite any previous result")
    raw = json.loads((directory / "fixed_inputs.json").read_text(encoding="utf-8"))
    rows = []
    error = None
    try:
        if not __debug__:
            raise RuntimeError("qualification must run without -O")
        rows.append(qualify_system(raw["system"]))
        rows.append(qualify_system(raw["system"], zero=True))
        rows.extend(qualify_counterexamples(F(raw["counterexample_delta"])))
    except Exception:
        error = traceback.format_exc()
    result = dict(schema="hepta-reachability-perturbation-rational-v1",
                  passed=error is None and len(rows) == 4 and all(row["passed"] for row in rows),
                  cases=rows, error=error,
                  counts=dict(problems=len(rows), fixed_target_problems=4,
                              noncommuting_systems=2, hard_counterexamples=2,
                              soft_analyses=sum("soft" in row for row in rows)),
                  scope="Exact rational checks for fixed known finite linear systems. No HCSN-to-full-model derivative chain, training, stochastic inverse, WAN, or speedup result.",
                  source_identities={name: dict(bytes=(directory/name).stat().st_size,
                                              sha256=hashlib.sha256((directory/name).read_bytes()).hexdigest())
                                     for name in ["qualify_perturbation.py", "fixed_inputs.json", "PROTOCOL.zh-CN.md"]},
                  execution=dict(python=sys.version, platform=platform.platform(),
                                 cpu_seconds=time.process_time()-cpu,
                                 wall_seconds=time.perf_counter()-started))
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, default=str, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"passed":result["passed"],"counts":result["counts"],
                      "error":error,"execution":result["execution"]},ensure_ascii=False,indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
