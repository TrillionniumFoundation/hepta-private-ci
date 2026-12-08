#!/usr/bin/env python3
"""Numerical checks of the Merton/output-generation clock mapping.

Scope: specified stochastic processes, concave quadratic allocation, and exact
finite support resource accounting. This script does not run a media generator,
train a neural network, or measure multimodal output quality.

Required: Python 3.10+, NumPy. SciPy, when available, provides an independent
SLSQP comparison; the active-set solver itself uses NumPy only.
"""

import argparse
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time

import numpy as np

try:
    import scipy
    from scipy.optimize import minimize
except ImportError:
    scipy = None
    minimize = None


SEED = 20261208017
N_SAMPLES = 262144


def objective(a: np.ndarray, g: np.ndarray, q: np.ndarray) -> float:
    return float(g @ a - 0.5 * a @ q @ a)


def active_set_maximum(g, q, costs, cap, simplex_cap=1.0):
    """Solve max g'a - .5 a'Qa, a>=0, sum(a)<=1, costs'a<=cap.

    All active subsets of at most n independent inequalities are enumerated.
    A positive definite Q makes the KKT conditions sufficient and the solution
    unique. This is suitable for a tiny research reference, not high-dimensional
    runtime optimization.
    """
    g = np.asarray(g, dtype=float)
    q = np.asarray(q, dtype=float)
    costs = np.asarray(costs, dtype=float)
    n = len(g)
    if q.shape != (n, n) or costs.shape != (n,):
        raise ValueError("incompatible dimensions")
    if not np.allclose(q, q.T, atol=1e-12, rtol=0):
        raise ValueError("Q must be symmetric")
    if np.linalg.eigvalsh(q)[0] <= 1e-12:
        raise ValueError("strict positive definiteness is required")
    if np.any(costs <= 0) or cap <= 0 or simplex_cap <= 0:
        raise ValueError("this reference requires positive costs and bounds")
    inequalities = np.vstack((-np.eye(n), np.ones(n), costs))
    bounds = np.r_[np.zeros(n), simplex_cap, cap]
    best = None
    candidates = 0
    for count in range(n + 1):
        for indices in itertools.combinations(range(n + 2), count):
            active = inequalities[list(indices)] if indices else np.zeros((0, n))
            active_bounds = bounds[list(indices)] if indices else np.zeros(0)
            kkt = np.block([[q, active.T], [active, np.zeros((count, count))]])
            rhs = np.r_[g, active_bounds]
            if np.linalg.matrix_rank(kkt, tol=1e-11) < n + count:
                continue
            solution = np.linalg.solve(kkt, rhs)
            allocation = solution[:n]
            multipliers = solution[n:]
            violation = inequalities @ allocation - bounds
            if np.max(violation) > 1e-9 or np.min(multipliers, initial=0.0) < -1e-9:
                continue
            candidates += 1
            value = objective(allocation, g, q)
            if best is None or value > best["objective"]:
                all_multipliers = np.zeros(n + 2)
                if indices:
                    all_multipliers[list(indices)] = multipliers
                best = {
                    "allocation": allocation,
                    "objective": value,
                    "active_constraints": list(indices),
                    "multipliers": all_multipliers,
                    "max_primal_violation": float(max(0.0, np.max(violation))),
                    "stationarity_residual": float(
                        np.max(
                            np.abs(
                                q @ allocation - g + inequalities.T @ all_multipliers
                            )
                        )
                    ),
                    "complementarity_residual": float(
                        np.max(np.abs(all_multipliers * violation))
                    ),
                }
    if best is None:
        raise RuntimeError("no valid KKT solution was found")
    best["feasible_kkt_candidates"] = candidates
    best["q_min_eigenvalue"] = float(np.linalg.eigvalsh(q)[0])
    return best


def scipy_check(g, q, costs, cap, reference):
    if minimize is None:
        return {"status": "not_run", "reason": "SciPy is not installed"}
    g, q, costs = np.asarray(g), np.asarray(q), np.asarray(costs)
    n = len(g)
    initial = np.full(n, min(0.1, cap / (2.0 * float(costs.sum()))))
    result = minimize(
        lambda a: -objective(a, g, q),
        initial,
        jac=lambda a: q @ a - g,
        method="SLSQP",
        bounds=[(0.0, None)] * n,
        constraints=[
            {
                "type": "ineq",
                "fun": lambda a: 1.0 - a.sum(),
                "jac": lambda a: -np.ones(n),
            },
            {"type": "ineq", "fun": lambda a: cap - costs @ a, "jac": lambda a: -costs},
        ],
        options={"ftol": 1e-12, "maxiter": 300, "disp": False},
    )
    gap = abs(float(-result.fun) - reference["objective"])
    max_difference = float(np.max(np.abs(result.x - reference["allocation"])))
    if not result.success or gap > 2e-8 or max_difference > 2e-5:
        raise AssertionError(
            ("independent optimizer disagreement", result.message, gap, max_difference)
        )
    return {
        "status": "passed",
        "method": "SLSQP",
        "iterations": int(result.nit),
        "objective": float(-result.fun),
        "allocation": result.x.tolist(),
        "absolute_objective_difference": gap,
        "maximum_allocation_difference": max_difference,
    }


def dense_grid_3d(g, q, costs, cap, divisions=180):
    """Independent grid over all three nonnegative coordinates, sum<=1."""
    best_value = -math.inf
    best_a = None
    checked = 0
    for i in range(divisions + 1):
        a0 = i / divisions
        for j in range(divisions + 1 - i):
            a1 = j / divisions
            a2 = np.arange(divisions + 1 - i - j, dtype=float) / divisions
            rows = np.column_stack((np.full(len(a2), a0), np.full(len(a2), a1), a2))
            rows = rows[rows @ costs <= cap + 1e-12]
            if len(rows) == 0:
                continue
            values = rows @ g - 0.5 * np.einsum("bi,ij,bj->b", rows, q, rows)
            index = int(np.argmax(values))
            checked += len(rows)
            if values[index] > best_value:
                best_value = float(values[index])
                best_a = rows[index]
    return {
        "divisions": divisions,
        "feasible_points": checked,
        "objective": best_value,
        "allocation": best_a.tolist(),
    }


def sample_ce(samples, eta):
    scaled = -eta * samples
    offset = float(np.max(scaled))
    weights = np.exp(scaled - offset)
    mean_weight = float(weights.mean())
    ce = -(offset + math.log(mean_weight)) / eta
    # Asymptotic Monte Carlo SE by the delta method, not an exact confidence bound.
    standard_error = float(
        weights.std(ddof=1) / math.sqrt(len(weights)) / (eta * mean_weight)
    )
    return {
        "estimate": ce,
        "asymptotic_mc_standard_error": standard_error,
        "sample_mean": float(samples.mean()),
        "sample_variance": float(samples.var(ddof=1)),
    }


def time_change_check(rng):
    mu = np.array([1.4, 1.1])
    variance = np.array([1.0, 1.0])
    eta = 1.0
    true_marginals = mu - 0.5 * eta * variance
    true_optimum = np.array([1.0, 0.0])
    # This allocation solves a DIFFERENT model: amplitudes a, not sqrt(a).
    mistaken = np.array([0.65, 0.35])
    grid = np.linspace(0.0, 1.0, 10001)
    allocations = np.column_stack((grid, 1.0 - grid))
    correct_values = allocations @ true_marginals
    wrong_values = allocations @ mu - 0.5 * eta * (allocations**2) @ variance
    correct_grid_opt = allocations[int(np.argmax(correct_values))]
    wrong_grid_opt = allocations[int(np.argmax(wrong_values))]
    assert np.allclose(correct_grid_opt, true_optimum, atol=1e-12, rtol=0)
    assert np.allclose(wrong_grid_opt, mistaken, atol=1e-12, rtol=0)
    actual_optimal_value = float(true_optimum @ true_marginals)
    actual_mistaken_value = float(mistaken @ true_marginals)
    loss = actual_optimal_value - actual_mistaken_value
    assert abs(loss - 0.105) < 1e-12
    normals = rng.normal(size=(N_SAMPLES, 2))
    comparisons = []
    for name, a in [
        ("correct_time_allocation", true_optimum),
        ("allocation_from_wrong_noise_model", mistaken),
    ]:
        increments = float(a @ mu) + normals @ np.sqrt(a * variance)
        ce = sample_ce(increments, eta)
        exact = float(a @ true_marginals)
        assert abs(ce["estimate"] - exact) < 0.025
        comparisons.append(
            {
                "policy": name,
                "allocation": a.tolist(),
                "exact_ce_under_time_change": exact,
                "exact_variance_under_time_change": float(a @ variance),
                "monte_carlo": ce,
            }
        )
    return {
        "status": "passed",
        "horizon": 1.0,
        "eta": eta,
        "drifts": mu.tolist(),
        "internal_variance_rates": variance.tolist(),
        "correct_model": "dZ_m=a_m*mu_m*dt+sqrt(a_m)*sigma_m*dW_m",
        "misapplied_model": "dZ_m=a_m*mu_m*dt+a_m*sigma_m*dW_m",
        "marginal_hamiltonians": true_marginals.tolist(),
        "dense_grid_optimum_correct_model": correct_grid_opt.tolist(),
        "dense_grid_optimum_misapplied_model": wrong_grid_opt.tolist(),
        "exact_utility_loss_of_misapplied_allocation": loss,
        "incorrectly_predicted_ce_at_misapplied_allocation": float(
            mistaken @ mu - 0.5 * eta * (mistaken**2) @ variance
        ),
        "grid_points": len(grid),
        "monte_carlo_samples": N_SAMPLES,
        "comparisons": comparisons,
    }


def shared_clock_noise_check(rng):
    """A valid shared-physical-noise model with an interior clock allocation.

    This complements, rather than generalizes, the independent-noise example.
    It uses explicitly opposite common-factor exposures and positive independent
    variance, so the two-channel covariance is positive definite in the interior.
    """
    mu = np.array([1.4, 1.1])
    eta, rho = 1.0, 0.8
    delta = float(mu[0] - mu[1])
    a1 = 0.5 * (1.0 + delta / math.sqrt(delta**2 + (eta * rho) ** 2))
    optimum = np.array([a1, 1.0 - a1])
    covariance = np.array(
        [
            [optimum[0], -rho * math.sqrt(np.prod(optimum))],
            [-rho * math.sqrt(np.prod(optimum)), optimum[1]],
        ]
    )
    exact_variance = float(covariance.sum())
    exact_ce = float(mu @ optimum - 0.5 * eta * exact_variance)
    grid = np.linspace(0.0, 1.0, 10001)
    values = (
        mu[1]
        + delta * grid
        - 0.5 * eta * (1.0 - 2.0 * rho * np.sqrt(grid * (1.0 - grid)))
    )
    grid_index = int(np.argmax(values))
    assert abs(grid[grid_index] - a1) <= 0.0001
    assert 0.0 <= exact_ce - float(values[grid_index]) < 1e-7
    eigenvalues = np.linalg.eigvalsh(covariance)
    assert eigenvalues[0] > 0
    normals = rng.normal(size=(N_SAMPLES, 3))
    increments = (
        float(mu @ optimum)
        + math.sqrt(rho)
        * (math.sqrt(optimum[0]) - math.sqrt(optimum[1]))
        * normals[:, 0]
        + math.sqrt(1.0 - rho)
        * (
            math.sqrt(optimum[0]) * normals[:, 1]
            + math.sqrt(optimum[1]) * normals[:, 2]
        )
    )
    observed = sample_ce(increments, eta)
    assert abs(observed["estimate"] - exact_ce) < 0.025
    best_boundary = float(max(mu - 0.5 * eta))
    assert exact_ce > best_boundary
    return {
        "status": "passed",
        "model": "shared physical Brownian factor with opposite exposures plus idiosyncratic noise",
        "common_factor_variance_fraction": rho,
        "unscaled_branch_correlation": -rho,
        "independent_variance_fraction": 1.0 - rho,
        "optimum_allocation": optimum.tolist(),
        "exact_joint_covariance_at_optimum": covariance.tolist(),
        "covariance_minimum_eigenvalue": float(eigenvalues[0]),
        "exact_aggregate_variance": exact_variance,
        "exact_ce": exact_ce,
        "best_boundary_ce": best_boundary,
        "exact_interior_advantage": exact_ce - best_boundary,
        "dense_grid_best_a1": float(grid[grid_index]),
        "dense_grid_best_ce": float(values[grid_index]),
        "monte_carlo": observed,
        "interpretation": "Interior optimality depends on the specified joint covariance; this is not an empirical claim of negative correlation between real modalities.",
    }


def preference_output_cross_noise_check(rng):
    """A single channel can hedge shared background/preference-related noise.

    dP=dW, dZ=-(a/2)dt-sqrt(a)dW, eta=1, terminal value P+Z.
    This unbounded Brownian example is explanatory mathematics, not the bounded
    repository preference profile or an admitted production model.
    """
    optimum = 0.25
    exact_ce = -0.25
    grid = np.linspace(0.0, 1.0, 10001)
    values = -0.5 + np.sqrt(grid) - grid
    index = int(np.argmax(values))
    assert abs(grid[index] - optimum) < 1e-12
    assert abs(values[index] - exact_ce) < 1e-12
    normals = rng.normal(size=N_SAMPLES)
    payoff = -0.5 * optimum + (1.0 - math.sqrt(optimum)) * normals
    observed = sample_ce(payoff, 1.0)
    assert abs(observed["estimate"] - exact_ce) < 0.025
    return {
        "status": "passed",
        "model": "dP=dW; dZ=-(a/2)dt-sqrt(a)dW",
        "terminal_value": "P_T+Z_T",
        "horizon": 1.0,
        "eta": 1.0,
        "exact_ce_formula": "-0.5+sqrt(a)-a",
        "optimum_allocation": optimum,
        "exact_ce": exact_ce,
        "endpoint_ce": [-0.5, -0.5],
        "interior_advantage": 0.25,
        "full_state_covariance_at_optimum": [[1.0, -0.5], [-0.5, 0.25]],
        "cross_covariance_formula": "-sqrt(a)",
        "grid_points": len(grid),
        "monte_carlo": observed,
        "interpretation": "Full-state affine covariance is needed; independence among output channels alone does not exclude preference-output cross terms.",
    }


def quadratic_and_covariance_check(rng):
    shared_loadings = np.array([1.0, 0.65, -0.2])
    idiosyncratic_variances = np.array([0.2, 0.35, 0.3])
    covariance = np.outer(shared_loadings, shared_loadings) + np.diag(
        idiosyncratic_variances
    )
    eta = 1.3
    cost_curvature = 0.2
    q = eta * covariance + cost_curvature * np.eye(3)
    g = np.array([1.35, 1.05, 0.90])
    costs = np.array([1.0, 2.0, 4.0])
    cap = 1.6
    full = active_set_maximum(g, q, costs, cap)
    independent = scipy_check(g, q, costs, cap, full)
    grid = dense_grid_3d(g, q, costs, cap)
    grid_gap = full["objective"] - grid["objective"]
    assert grid_gap >= -1e-10 and grid_gap < 0.01

    q_diagonal = eta * np.diag(np.diag(covariance)) + cost_curvature * np.eye(3)
    diagonal = active_set_maximum(g, q_diagonal, costs, cap)
    diagonal_true_value = objective(diagonal["allocation"], g, q)
    diagonal_regret = full["objective"] - diagonal_true_value
    assert diagonal_regret >= -1e-10

    # One shared Brownian driver plus independent branch drivers. This is an
    # explicit affine-amplitude portfolio process, NOT internal clock scaling.
    normals = rng.normal(size=(N_SAMPLES, 4))
    increments = (
        normals[:, :1] * shared_loadings[None, :]
        + normals[:, 1:] * np.sqrt(idiosyncratic_variances)[None, :]
    )
    observed_covariance = np.cov(increments, rowvar=False, ddof=1)
    covariance_error = float(np.max(np.abs(observed_covariance - covariance)))
    assert covariance_error < 0.025
    a = full["allocation"]
    scalar_increments = increments @ a
    exact_variance = float(a @ covariance @ a)
    observed_variance = float(scalar_increments.var(ddof=1))
    assert abs(observed_variance - exact_variance) < 0.025

    # Edge and randomized cases exercise active budgets, zero allocations and
    # inactive simplex bounds. Each uses a fresh independent optimizer run.
    cases = [
        (np.array([2.2, 0.1, 0.1]), q, costs, 1.6),
        (np.array([0.1, 0.2, 2.0]), q, costs, 1.1),
        (np.array([-0.1, -0.4, -0.2]), q, costs, 1.6),
    ]
    for _ in range(24):
        raw = rng.normal(size=(3, 3))
        random_q = raw.T @ raw + 0.15 * np.eye(3)
        random_g = rng.normal(loc=0.75, scale=0.8, size=3)
        random_costs = rng.uniform(0.4, 4.0, size=3)
        random_cap = float(rng.uniform(0.3, 2.5))
        cases.append((random_g, random_q, random_costs, random_cap))
    checks = []
    for case_g, case_q, case_costs, case_cap in cases:
        solution = active_set_maximum(case_g, case_q, case_costs, case_cap)
        comparison = scipy_check(case_g, case_q, case_costs, case_cap, solution)
        assert solution["stationarity_residual"] < 1e-8
        assert solution["complementarity_residual"] < 1e-8
        checks.append(
            {
                "active_constraints": solution["active_constraints"],
                "objective": solution["objective"],
                "comparison": comparison,
            }
        )
    return {
        "status": "passed",
        "model": "dR=a' mu dt + a' sigma dW",
        "risk_aversion": eta,
        "additional_control_cost_curvature": cost_curvature,
        "reward_gradient": g.tolist(),
        "costs": costs.tolist(),
        "cost_cap": cap,
        "shared_loadings": shared_loadings.tolist(),
        "idiosyncratic_variances": idiosyncratic_variances.tolist(),
        "true_covariance": covariance.tolist(),
        "quadratic_matrix": q.tolist(),
        "active_set_result": full,
        "independent_scipy_result": independent,
        "dense_grid": grid,
        "active_set_minus_grid_objective": grid_gap,
        "diagonal_covariance_allocation": diagonal["allocation"].tolist(),
        "diagonal_allocation_evaluated_under_true_covariance": diagonal_true_value,
        "exact_regret_from_ignoring_covariance": diagonal_regret,
        "monte_carlo_samples": N_SAMPLES,
        "observed_covariance": observed_covariance.tolist(),
        "maximum_covariance_entry_error": covariance_error,
        "exact_aggregate_variance": exact_variance,
        "observed_aggregate_variance": observed_variance,
        "independent_validation_case_count": len(checks),
        "other_cases": checks,
    }


def budget_and_stop_check():
    # Joint episode outcomes: costs and durations of TEXT and IMAGE share a
    # latent difficulty. No factorizability assumption is made.
    environments = [
        {"name": "normal_both", "p": Fraction(3, 5), "text": (1, 1), "image": (2, 1)},
        {"name": "heavy_text", "p": Fraction(3, 20), "text": (3, 2), "image": (2, 1)},
        {"name": "heavy_image", "p": Fraction(3, 20), "text": (1, 1), "image": (4, 3)},
        {"name": "heavy_both", "p": Fraction(1, 10), "text": (3, 2), "image": (4, 3)},
    ]
    assert sum((e["p"] for e in environments), Fraction()) == 1
    initial_budget, initial_time = 8, 6
    delivery_cost, delivery_duration = 1, 1
    max_cost = {"text": 3, "image": 4}
    max_duration = {"text": 2, "image": 3}
    refinement_outcomes = [(Fraction(3, 5), 1, 1), (Fraction(2, 5), 2, 1)]
    completed = []

    def obligation_reserve(mask):
        pending = [name for name, bit in [("text", 1), ("image", 2)] if not mask & bit]
        return (
            delivery_cost + sum(max_cost[n] for n in pending),
            delivery_duration + sum(max_duration[n] for n in pending),
        )

    def walk(env, budget, remaining_time, mask, refinements, probability, trace):
        # At every event the actual emitted prefix and remaining resources are
        # state. STOP is legal only after both requested outputs can be delivered.
        assert budget >= 0 and remaining_time >= 0
        if mask != 3:
            legal = []
            for name, bit in [("text", 1), ("image", 2)]:
                if mask & bit:
                    continue
                reserve_cost, reserve_time = obligation_reserve(mask | bit)
                if (
                    budget >= max_cost[name] + reserve_cost
                    and remaining_time >= max_duration[name] + reserve_time
                ):
                    legal.append((name, bit))
            if not legal:
                raise AssertionError("the robust policy reached an undeliverable state")
            # A fixed deterministic selection among legally feasible controls.
            name, bit = legal[-1]
            actual_cost, actual_duration = env[name]
            walk(
                env,
                budget - actual_cost,
                remaining_time - actual_duration,
                mask | bit,
                refinements,
                probability,
                trace
                + [
                    {
                        "action": name,
                        "actual_cost": actual_cost,
                        "actual_duration": actual_duration,
                    }
                ],
            )
        elif (
            refinements < 2
            and budget >= 2 + delivery_cost
            and remaining_time >= 1 + delivery_duration
        ):
            for p, cost, duration in refinement_outcomes:
                walk(
                    env,
                    budget - cost,
                    remaining_time - duration,
                    mask,
                    refinements + 1,
                    probability * p,
                    trace
                    + [
                        {
                            "action": "refine",
                            "actual_cost": cost,
                            "actual_duration": duration,
                        }
                    ],
                )
        else:
            assert budget >= delivery_cost and remaining_time >= delivery_duration
            trace = trace + [
                {
                    "action": "stop_and_deliver",
                    "actual_cost": delivery_cost,
                    "actual_duration": delivery_duration,
                }
            ]
            cost = sum(a["actual_cost"] for a in trace)
            duration = sum(a["actual_duration"] for a in trace)
            assert cost <= initial_budget and duration <= initial_time
            assert sum(a["action"] == "stop_and_deliver" for a in trace) == 1
            completed.append(
                {
                    "environment": env["name"],
                    "probability": probability,
                    "cost": cost,
                    "duration": duration,
                    "remaining_budget": initial_budget - cost,
                    "remaining_time": initial_time - duration,
                    "trace": trace,
                }
            )

    for environment in environments:
        walk(environment, initial_budget, initial_time, 0, 0, environment["p"], [])
    probability_total = sum((p["probability"] for p in completed), Fraction())
    assert probability_total == 1

    # A weaker expected-cost/time admission at (6,5) admits both modules and
    # delivery, yet the shared heavy outcome violates both pathwise limits.
    naive_budget, naive_time = 6, 5
    expected_cost = sum(
        (e["p"] * (e["text"][0] + e["image"][0] + delivery_cost) for e in environments),
        Fraction(),
    )
    expected_time = sum(
        (
            e["p"] * (e["text"][1] + e["image"][1] + delivery_duration)
            for e in environments
        ),
        Fraction(),
    )
    violation_probability = sum(
        (
            e["p"]
            for e in environments
            if e["text"][0] + e["image"][0] + delivery_cost > naive_budget
            or e["text"][1] + e["image"][1] + delivery_duration > naive_time
        ),
        Fraction(),
    )
    assert expected_cost <= naive_budget and expected_time <= naive_time
    assert violation_probability == Fraction(1, 10)
    p_heavy_text = sum((e["p"] for e in environments if e["text"][0] == 3), Fraction())
    p_heavy_image = sum(
        (e["p"] for e in environments if e["image"][0] == 4), Fraction()
    )
    p_heavy_both = environments[-1]["p"]
    return {
        "status": "passed",
        "initial_budget": initial_budget,
        "initial_time": initial_time,
        "required_modalities": ["text", "image"],
        "stop_delivery_cost": delivery_cost,
        "stop_delivery_duration": delivery_duration,
        "enumerated_terminal_paths": len(completed),
        "enumerated_probability_mass": probability_total,
        "pathwise_resource_violations": 0,
        "maximum_actual_cost": max(p["cost"] for p in completed),
        "maximum_actual_duration": max(p["duration"] for p in completed),
        "minimum_remaining_budget": min(p["remaining_budget"] for p in completed),
        "minimum_remaining_time": min(p["remaining_time"] for p in completed),
        "all_paths_deliver_both_and_charge_stop_once": True,
        "expected_cost_only_counterexample": {
            "budget": naive_budget,
            "time_limit": naive_time,
            "expected_cost": expected_cost,
            "expected_duration": expected_time,
            "passes_expected_admission": True,
            "exact_pathwise_violation_probability": violation_probability,
        },
        "joint_noise": {
            "p_heavy_text": p_heavy_text,
            "p_heavy_image": p_heavy_image,
            "true_p_heavy_both": p_heavy_both,
            "incorrect_independent_p_heavy_both": p_heavy_text * p_heavy_image,
            "heavy_indicator_covariance": p_heavy_both - p_heavy_text * p_heavy_image,
        },
        "paths": completed,
    }


def encode_json(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Fraction):
        return {
            "numerator": value.numerator,
            "denominator": value.denominator,
            "float": float(value),
        }
    raise TypeError(type(value).__name__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("portfolio_clock_results.json"),
    )
    args = parser.parse_args()
    start = time.perf_counter()
    rng = np.random.default_rng(SEED)
    result = {
        "schema": "hepta.research.portfolio_clock_reference.v1",
        "scope": "mathematical_mapping_and_numerical_reference_only",
        "neural_network_calls": 0,
        "media_encoder_calls": 0,
        "training_steps": 0,
        "seed": SEED,
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
        "scipy_version": scipy.__version__ if scipy is not None else None,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "time_change": time_change_check(rng),
        "shared_physical_noise_clock": shared_clock_noise_check(rng),
        "preference_output_cross_noise": preference_output_cross_noise_check(rng),
        "quadratic_portfolio": quadratic_and_covariance_check(rng),
        "pathwise_budget": budget_and_stop_check(),
    }
    result["elapsed_seconds"] = time.perf_counter() - start
    result["overall_status"] = "passed"
    args.output.write_text(
        json.dumps(
            result, default=encode_json, indent=2, ensure_ascii=False, allow_nan=False
        )
        + "\n"
    )
    summary = {
        "output": str(args.output.resolve()),
        "status": result["overall_status"],
        "time_change_misapplication_loss": result["time_change"][
            "exact_utility_loss_of_misapplied_allocation"
        ],
        "shared_noise_interior_advantage": result["shared_physical_noise_clock"][
            "exact_interior_advantage"
        ],
        "quadratic_optimum": result["quadratic_portfolio"]["active_set_result"][
            "allocation"
        ],
        "independent_optimizer_cases": result["quadratic_portfolio"][
            "independent_validation_case_count"
        ]
        + 1,
        "covariance_omission_regret": result["quadratic_portfolio"][
            "exact_regret_from_ignoring_covariance"
        ],
        "pathwise_budget_violations": result["pathwise_budget"][
            "pathwise_resource_violations"
        ],
        "naive_expected_budget_violation_probability": result["pathwise_budget"][
            "expected_cost_only_counterexample"
        ]["exact_pathwise_violation_probability"],
        "elapsed_seconds": result["elapsed_seconds"],
    }
    print(json.dumps(summary, default=encode_json, indent=2))


if __name__ == "__main__":
    main()
