"""Finite nonlinear checks for terminal conditions and local parameter inverses.

This polynomial reference does not load an LLM or provide rounding enclosures.
Analytic answers are compared with independent scalar optimization and roots.
"""

import json
import math

import numpy as np
from scipy.optimize import brentq, minimize_scalar


def model(theta, inputs):
    a, b = np.asarray(theta, dtype=float)
    inputs = np.asarray(inputs, dtype=float)
    return a * inputs + b * b * inputs * inputs


def jacobian(theta, inputs):
    inputs = np.asarray(inputs, dtype=float)
    return np.column_stack((inputs, 2.0 * theta[1] * inputs * inputs))


def close(actual, expected, tolerance=3e-12):
    np.testing.assert_allclose(actual, expected, atol=tolerance, rtol=tolerance)


def upper(actual, bound, name, tolerance=5e-14):
    if not math.isfinite(float(actual)) or not math.isfinite(float(bound)):
        raise AssertionError(name + ": nonfinite")
    if actual > bound + tolerance * max(1.0, abs(actual), abs(bound)):
        raise AssertionError(f"{name}: {actual} > {bound}")


def verify_observation_fibers():
    records = []
    for b in [0.0, 0.25, 0.5, 1.0, -1.0]:
        theta = np.array([1.0 - b * b, b])
        residual = model(theta, [1.0]) - 1.0
        gradient = jacobian(theta, [1.0]).T @ residual
        close(residual, [0.0])
        close(gradient, np.zeros(2))
        records.append({
            "parameters": theta.tolist(),
            "observed_output": float(model(theta, [1.0])[0]),
            "unobserved_output_x2": float(model(theta, [2.0])[0]),
            "terminal_value": float(residual @ residual / 2),
            "terminal_costate": gradient.tolist(),
        })
    if len({item["unobserved_output_x2"] for item in records}) < 3:
        raise AssertionError("observation fibers must change unobserved outputs")
    grid = np.linspace(-2.0, 2.0, 9)
    close(model([0.5, 0.75], grid), model([0.5, -0.75], grid))
    close(jacobian([0.0, 0.0], [1.0]) @ np.array([0.0, 0.25]), [0.0])
    close(model([0.0, 0.25], [1.0]), [0.0625])
    close(model([-0.0625, 0.25], [1.0]), [0.0])
    return records


def verify_metric_selection():
    records = []
    for qa, qb in [(1.0, 1.0), (1.0, 4.0), (4.0, 1.0)]:
        z_star = max(1.0 - qb / (2.0 * qa), 0.0)
        a_star = 1.0 - z_star

        def objective(z):
            return 0.5 * (qa * (1.0 - z) ** 2 + qb * z)

        numerical = minimize_scalar(objective, bounds=(0.0, 3.0), method="bounded",
                                    options={"xatol": 1e-14, "maxiter": 500})
        if not numerical.success:
            raise AssertionError("independent scalar optimization failed")
        oracle_z = min([0.0, 3.0, float(numerical.x)], key=objective)
        close(objective(z_star), objective(oracle_z), 2e-11)
        parameters = []
        for sign in ([1.0, -1.0] if z_star > 0 else [1.0]):
            theta = np.array([a_star, sign * math.sqrt(z_star)])
            multiplier = -qa * a_star
            close(model(theta, [1.0]), [1.0])
            close(np.diag([qa, qb]) @ theta
                  + jacobian(theta, [1.0])[0] * multiplier, [0.0, 0.0])
            parameters.append(theta.tolist())
        records.append({
            "metric_diagonal": [qa, qb], "optimal_parameters": parameters,
            "minimum_energy": objective(z_star),
            "independent_oracle_energy": objective(oracle_z),
            "linearized_minimum_parameters": [1.0, 0.0],
            "linearized_minimum_energy": qa / 2.0,
        })
    close(records[0]["minimum_energy"], 3.0 / 8.0)
    if not records[0]["minimum_energy"] < records[0]["linearized_minimum_energy"]:
        raise AssertionError("a tangent-null direction must improve nonlinear matching")
    return records


def verify_terminal_conditions():
    records = []
    hard_theta = np.array([0.5, math.sqrt(0.5)])
    hard_multiplier = -0.5
    hard_costate = jacobian(hard_theta, [1.0])[0] * hard_multiplier
    close(hard_costate, -hard_theta)
    close(model(hard_theta, [1.0]), [1.0])
    for penalty in [2.0, 4.0, 16.0, 64.0]:
        theta = np.array([0.5, math.sqrt((1.0 - 1.0 / penalty) / 2.0)])
        residual = float(model(theta, [1.0])[0] - 1.0)
        value = penalty * residual * residual / 2.0
        costate = penalty * residual * jacobian(theta, [1.0])[0]
        close(residual, -1.0 / (2.0 * penalty))
        close(value, 1.0 / (8.0 * penalty))
        close(costate + theta, np.zeros(2))
        close(penalty * residual, hard_multiplier)
        total = float(theta @ theta / 2.0 + value)
        close(total, 3.0 / 8.0 - 1.0 / (8.0 * penalty))
        scalar_oracle = minimize_scalar(
            lambda z: penalty * (1.0 - z) ** 2 / (2.0 * (1.0 + penalty)) + z / 2.0,
            bounds=(0.0, 2.0), method="bounded", options={"xatol": 1e-14})
        if not scalar_oracle.success:
            raise AssertionError("independent penalty oracle failed")
        close(total, scalar_oracle.fun, 2e-11)
        records.append({
            "penalty": penalty, "parameters": theta.tolist(),
            "output_residual": residual, "terminal_value": value,
            "terminal_costate": costate.tolist(),
            "penalty_times_residual": penalty * residual,
            "running_plus_terminal_cost": total,
            "independent_penalty_oracle_cost": float(scalar_oracle.fun),
        })
    regularization = 0.5
    soft_minima = [np.array([0.5, 0.5]), np.array([0.5, -0.5])]
    soft_values = []
    for theta in soft_minima:
        residual = model(theta, [1.0]) - 1.0
        gradient = jacobian(theta, [1.0]).T @ residual + regularization * theta
        close(gradient, [0.0, 0.0])
        soft_values.append(float(residual @ residual / 2.0
                                 + regularization * (theta @ theta) / 2.0))
    close(soft_values, [5.0 / 32.0, 5.0 / 32.0])
    return {
        "hard_optimal_parameters": hard_theta.tolist(),
        "hard_terminal_multiplier": hard_multiplier,
        "hard_terminal_costate": hard_costate.tolist(),
        "incorrect_zero_costate_norm_error": float(np.linalg.norm(hard_costate)),
        "penalty_sequence": records, "positive_regularization": regularization,
        "two_nonlinear_global_minima": [theta.tolist() for theta in soft_minima],
        "two_minimum_objectives": soft_values,
    }


def verify_nonlinear_reachability():
    j = jacobian(np.zeros(2), [1.0, -1.0])
    if np.linalg.matrix_rank(j) != 1:
        raise AssertionError("the tangent map must be rank deficient")
    records = []
    for epsilon in [2.0 ** -8, 2.0 ** -16, 2.0 ** -24]:
        target = np.array([epsilon, epsilon])
        linear_delta = np.linalg.pinv(j) @ target
        tangent_residual = float(np.linalg.norm(j @ linear_delta - target))
        close(tangent_residual, math.sqrt(2.0) * epsilon)
        theta = np.array([0.0, math.sqrt(epsilon)])
        close(model(theta, [1.0, -1.0]), target)
        records.append({
            "epsilon": epsilon, "tangent_residual": tangent_residual,
            "exact_nonlinear_parameters": theta.tolist(),
            "nonlinear_output_residual": float(np.linalg.norm(model(theta, [1.0, -1.0]) - target)),
            "parameter_to_target_norm_ratio": float(np.linalg.norm(theta) / np.linalg.norm(target)),
        })
    if not records[-1]["parameter_to_target_norm_ratio"] > 200.0 * records[0]["parameter_to_target_norm_ratio"]:
        raise AssertionError("the nonlinear inverse must lose uniform Lipschitz stability")
    return {"initial_jacobian": j.tolist(), "cases": records}


def local_inverse_case(name, basis, approximate_jacobian):
    base = np.array([0.0, 0.5])
    basis = np.asarray(basis, dtype=float)
    approximate = np.asarray(approximate_jacobian, dtype=float)
    close(basis.T @ basis, np.eye(basis.shape[1]))
    actual = jacobian(base, [1.0]) @ basis
    derivative_error = float(np.linalg.norm(actual - approximate, ord=2))
    sigma = float(np.linalg.svd(approximate, compute_uv=False)[-1])
    if not sigma > derivative_error:
        raise AssertionError("a positive singular gap is required")
    reduced_p = approximate.T[:, 0] / float((approximate @ approximate.T)[0, 0])
    p = basis @ reduced_p
    r, curvature, radius = 1.0 / 16.0, 2.0, 0.25
    error_fraction = derivative_error / sigma
    z_radius = 2.0 * r / (1.0 - error_fraction)
    contraction = error_fraction + curvature * z_radius / (sigma * sigma)
    if not contraction < 1.0 or z_radius / sigma > radius:
        raise AssertionError("local theorem hypotheses failed")
    linear_coefficient = float(jacobian(base, [1.0])[0] @ p)
    quadratic_coefficient = float(p[1] * p[1])

    def exact_z(target):
        return 2.0 * target / (linear_coefficient
                              + math.sqrt(linear_coefficient ** 2
                                          + 4.0 * quadratic_coefficient * target))

    z_star, z = exact_z(r), r
    correction_bound = (
        error_fraction * z_radius + curvature * z_radius ** 2 / (2.0 * sigma ** 2)
    ) / sigma
    upper(np.linalg.norm(p * (z_star - r)), correction_bound, "nonlinear correction")
    iterations = []
    for iteration in range(30):
        forward = float(model(base + p * z, [1.0])[0] - model(base, [1.0])[0])
        residual = abs(forward - r)
        actual_error = float(np.linalg.norm(p * (z - z_star)))
        posterior = residual / (sigma * (1.0 - contraction))
        upper(actual_error, posterior, "a posteriori inverse bound")
        next_z = z + r - forward
        upper(abs(next_z - z_star), contraction * abs(z - z_star), "actual contraction")
        iterations.append({
            "iteration": iteration, "z": z, "output_residual": residual,
            "actual_parameter_error": actual_error, "posterior_parameter_error_bound": posterior,
        })
        if residual < 2e-15:
            break
        z = next_z
    else:
        raise AssertionError("local example did not converge")
    close(model(base + p * z_star, [1.0]), [0.25 + r])
    independent_z = brentq(
        lambda value: linear_coefficient * value + quadratic_coefficient * value ** 2 - r,
        0.0, z_radius, xtol=1e-15)
    close(z_star, independent_z)
    target_noise = 2.0 ** -12
    common_radius = 2.0 * (r + target_noise) / (1.0 - error_fraction)
    common_q = error_fraction + curvature * common_radius / sigma ** 2
    noise_change = float(np.linalg.norm(p * (exact_z(r + target_noise) - z_star)))
    noise_bound = target_noise / (sigma * (1.0 - common_q))
    upper(noise_change, noise_bound, "target perturbation")
    reduced_delta = reduced_p * r
    simulated_error = np.full(len(reduced_delta), 2.0 ** -15)
    simulated_error[-1] *= -1.0
    install_norm, proposal_norm = map(float, (np.linalg.norm(simulated_error),
                                              np.linalg.norm(reduced_delta)))
    if proposal_norm + install_norm > radius:
        raise AssertionError("simulated perturbation left the trusted region")
    actual_residual = abs(float(model(base + basis @ (reduced_delta + simulated_error), [1.0])[0]
                                - model(base, [1.0])[0] - r - target_noise))
    combined_bound = (
        abs(float((approximate @ reduced_delta)[0] - r))
        + derivative_error * proposal_norm + target_noise
        + (float(np.linalg.norm(approximate, ord=2)) + derivative_error) * install_norm
        + 0.5 * curvature * (proposal_norm + install_norm) ** 2
    )
    upper(actual_residual, combined_bound, "combined derivative/target/increment error")
    return {
        "name": name, "basis": basis.tolist(), "approximate_jacobian": approximate.tolist(),
        "jacobian_error_bound": derivative_error, "minimum_singular_value": sigma,
        "curvature_bound": curvature, "parameter_radius": radius,
        "z_radius": z_radius, "contraction_bound": contraction,
        "exact_section_increment": (p * z_star).tolist(), "linear_increment": (p * r).tolist(),
        "section_energy": float((p * z_star) @ (p * z_star) / 2.0),
        "noise_actual_parameter_change": noise_change, "noise_parameter_bound": noise_bound,
        "simulated_increment_error": install_norm,
        "combined_actual_output_residual": actual_residual, "combined_output_bound": combined_bound,
        "iterations": iterations,
    }


def verify_all():
    local_cases = [
        local_inverse_case("exact_full_jacobian", np.eye(2), [[1.0, 1.0]]),
        local_inverse_case("bounded_jacobian_error", np.eye(2), [[1.0, 1.1]]),
        local_inverse_case("true_linear_constraint_delta_a_zero", [[0.0], [1.0]], [[1.0]]),
    ]
    target = 5.0 / 16.0
    optimal_b = brentq(lambda b: 2.0 * b ** 3 + (1.0 - 2.0 * target) * b - 0.5,
                       0.0, 1.0, xtol=1e-15)
    optimal_theta = np.array([target - optimal_b ** 2, optimal_b])
    optimal_delta = optimal_theta - np.array([0.0, 0.5])
    optimal_energy = float(optimal_delta @ optimal_delta / 2.0)
    close(model(optimal_theta, [1.0]), [target])
    close(optimal_delta + jacobian(optimal_theta, [1.0])[0] * (-optimal_delta[0]),
          [0.0, 0.0])
    section_energy = local_cases[0]["section_energy"]
    if not section_energy > optimal_energy + 1e-9:
        raise AssertionError("the fixed inverse section must differ from nonlinear energy minimization")
    return {
        "status": "ok",
        "numerical_semantics": "finite polynomial examples; floating-point diagnostics, no rounding enclosure",
        "observation_fibers": verify_observation_fibers(),
        "metric_selection": verify_metric_selection(),
        "terminal_conditions": verify_terminal_conditions(),
        "tangent_versus_nonlinear_reachability": verify_nonlinear_reachability(),
        "local_inverse_cases": local_cases,
        "nonlinear_energy_comparison": {
            "actual_minimum_parameters": optimal_theta.tolist(),
            "actual_minimum_increment": optimal_delta.tolist(),
            "actual_minimum_energy": optimal_energy,
            "fixed_section_energy": section_energy,
            "section_excess_energy": section_energy - optimal_energy,
        },
    }


if __name__ == "__main__":
    print(json.dumps(verify_all(), indent=2, sort_keys=True, allow_nan=False))
