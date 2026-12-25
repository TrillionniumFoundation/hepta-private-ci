#!/usr/bin/env python3
"""Finite checks for UNIFORM_FINITE_SUPPORT_ZH.md, using only the stdlib.

No model, media, network, fitted dataset, or cloud resource is used.  Enumeration
is a finite sanity check; it is not a proof of concentration or a coverage trial.
"""

import argparse
from fractions import Fraction
from itertools import product
import json
import math
from pathlib import Path


def compositions(total: int, parts: int):
    if parts == 1:
        yield (total,)
    else:
        for first in range(total + 1):
            for tail in compositions(total - first, parts - 1):
                yield (first,) + tail


def tv_by_all_subsets(p, q):
    """Exact rational maximum over every event, including empty and full."""
    largest = Fraction(0)
    for bits in product((0, 1), repeat=len(p)):
        difference = sum((pi - qi) * bit for pi, qi, bit in zip(p, q, bits))
        largest = max(largest, difference)
    l1_half = sum(abs(pi - qi) for pi, qi in zip(p, q)) / 2
    assert largest == l1_half
    return largest


def ce(values, probabilities, eta):
    assert eta > 0 and math.isfinite(eta)
    assert len(values) == len(probabilities) > 0
    center = min(values)
    moment = math.fsum(float(p) * math.exp(-eta * (v - center))
                       for p, v in zip(probabilities, values))
    return center - math.log(moment) / eta


def modulus(width, distance, eta):
    assert 0 <= distance <= 1 and width >= 0 and eta > 0
    return math.log1p(distance * math.expm1(eta * width)) / eta


def tv_radius(support_size, sample_count, alpha_cell):
    assert support_size >= 1 and sample_count >= 1 and 0 < alpha_cell < 1
    if support_size == 1:
        return 0.0
    log_subsets = (support_size * math.log(2.0)
                   + math.log1p(-math.exp((1 - support_size) * math.log(2.0))))
    return min(1.0, math.sqrt((log_subsets - math.log(alpha_cell))
                              / (2.0 * sample_count)))


def verify_tv_continuation_grid():
    laws = [tuple(Fraction(n, 5) for n in row) for row in compositions(5, 3)]
    # Two atoms share the same successor but carry distinct rewards.
    rewards, successors = (-0.25, 0.25, 0.0), (0, 0, 1)
    continuation_grid = (-0.75, -0.375, 0.0, 0.375, 0.75)
    eta_grid = (0.25, 1.0, 3.0)
    checked = 0
    max_excess = max_gap = 0.0
    for p, q in product(laws, repeat=2):
        distance = float(tv_by_all_subsets(p, q))
        for v in product(continuation_grid, repeat=2):
            x = tuple(r + v[s] for r, s in zip(rewards, successors))
            assert all(-1.0 <= payoff <= 1.0 for payoff in x)
            for eta in eta_grid:
                gap = abs(ce(x, p, eta) - ce(x, q, eta))
                bound = modulus(2.0, distance, eta)
                max_excess = max(max_excess, gap - bound)
                max_gap = max(max_gap, gap)
                assert gap <= bound + 2e-12
                checked += 1
    return {
        "probability_laws": len(laws), "exact_subset_tv_comparisons": len(laws) ** 2,
        "joint_atoms": [[r, s] for r, s in zip(rewards, successors)],
        "continuation_grid_points": len(continuation_grid) ** 2,
        "eta_grid": eta_grid, "ce_comparisons": checked,
        "max_ce_gap": max_gap, "maximum_floating_excess_over_bound": max_excess,
        "continuum_uniformity_claimed_from_grid": False,
    }


def verify_sharpness():
    comparisons, max_error = 0, 0.0
    for eta, width, distance in product((0.25, 1.0, 3.0), (0.0, 0.5, 2.0),
                                        (0.0, 1 / 16, 0.25, 0.75, 1.0)):
        x = (-0.5, -0.5 + width)
        p, q = (0.0, 1.0), (distance, 1.0 - distance)
        observed = abs(ce(x, p, eta) - ce(x, q, eta))
        bound = modulus(width, distance, eta)
        max_error = max(max_error, abs(observed - bound))
        assert abs(observed - bound) < 2e-12
        comparisons += 1
    return {"two_atom_equalities": comparisons, "maximum_absolute_error": max_error}


def shared_policy_counterexample():
    rows = []
    for p in (0.0, 0.5, 1.0):
        moments = ((1 - p) * math.exp(-4) + p * math.exp(-5),
                   (1 - p) + p * math.exp(0.5))
        slopes = (math.exp(-5) - math.exp(-4), math.exp(0.5) - 1)
        values = tuple(-math.log(m) for m in moments)
        conditional_gradients = tuple(-d / m for d, m in zip(slopes, moments))
        tilted = tuple(m / math.fsum(moments) for m in moments)
        mean_gradient = math.fsum(conditional_gradients) / 2
        root_gradient = -math.fsum(slopes) / math.fsum(moments)
        chain_gradient = math.fsum(w * d for w, d in zip(tilted, conditional_gradients))
        assert abs(root_gradient - chain_gradient) < 1e-14
        rows.append({"shared_probability": p, "conditional_values": values,
                     "mean_conditional": math.fsum(values) / 2,
                     "root_ce": -math.log(math.fsum(moments) / 2),
                     "mean_derivative_wrt_p": mean_gradient,
                     "root_derivative_wrt_p": root_gradient,
                     "tilted_context_weights": tilted})
    assert rows[2]["mean_conditional"] > rows[0]["mean_conditional"]
    assert rows[2]["root_ce"] < rows[0]["root_ce"]
    assert rows[1]["mean_derivative_wrt_p"] > 0 > rows[1]["root_derivative_wrt_p"]
    return {"eta": 1, "prior": [0.5, 0.5], "returns": [[4, 5], [0, -0.5]],
            "rows": rows, "mean_optimum_p": 1, "root_optimum_p": 0,
            "natural_task_measurement": False}


def reused_target_counterexample():
    support, n, alpha = 4096, 32, 0.05
    # Every possible dataset has at most n distinct successors.  This evaluates
    # the largest possible true CE and hence the smallest possible error.
    observed_mass_upper_bound = n / support
    true_ce_upper = -math.log(observed_mass_upper_bound * math.exp(-1)
                             + (1 - observed_mass_upper_bound) * math.exp(1))
    minimum_error = 1 - true_ce_upper
    falsely_frozen_distance = math.sqrt(math.log(2 / alpha) / (2 * n))
    wrongly_applied_fixed_target_radius = min(2.0, math.expm1(2)
                                             * falsely_frozen_distance)
    valid_uniform_distance = tv_radius(support, n, alpha)
    valid_radius = modulus(2.0, valid_uniform_distance, 1.0)
    assert minimum_error > wrongly_applied_fixed_target_radius
    assert valid_uniform_distance == 1.0 and valid_radius == 2.0
    return {
        "support_size": support, "sample_count": n,
        "empirical_ce_for_every_dataset": 1.0,
        "true_ce_upper_bound_for_every_dataset": true_ce_upper,
        "minimum_error_over_all_datasets": minimum_error,
        "incorrect_frozen_target_radius_if_misapplied": wrongly_applied_fixed_target_radius,
        "valid_uniform_tv_radius": valid_uniform_distance,
        "valid_uniform_ce_radius": valid_radius,
        "samples_generated": False,
    }


def finite_horizon_actor_check():
    eta, horizon, states, actions = 0.75, 2, (0, 1), (0, 1)
    terminal = {0: -0.2, 1: 0.3}
    true, empirical = {}, {}
    for t, s, a in product(range(horizon), states, actions):
        # Each cell is a paired reward/successor law on two atoms.
        rewards = (-0.25 + 0.1 * s + 0.1 * a, 0.45 - 0.1 * s + 0.05 * a)
        p = Fraction(2 + ((t + 2 * s + a) % 4), 8)
        q = p + (Fraction(1, 16) if (t + s + a) % 2 else -Fraction(1, 16))
        true[t, s, a] = (rewards, (p, 1 - p))
        empirical[t, s, a] = (rewards, (q, 1 - q))

    def tables(kernels, policy=None):
        values, qs = [None] * horizon + [terminal.copy()], {}
        for t in reversed(range(horizon)):
            values[t] = {}
            for s in states:
                row = []
                for a in actions:
                    rewards, probs = kernels[t, s, a]
                    q = ce([rewards[i] + values[t + 1][i] for i in states], probs, eta)
                    qs[t, s, a] = q
                    row.append(q)
                values[t][s] = max(row) if policy is None else ce(row, policy, eta)
        return values, qs

    optimum, _ = tables(true)
    estimated, estimated_q = tables(empirical)
    # Globally shared stochastic actor: the same parameter at both times/states.
    policy = (0.7, 0.3)
    actor_values, _ = tables(true, policy)
    widths = (2.0, 1.25)  # valid total reward+terminal ranges; terminal width=.5
    deltas, actor_gaps = [], []
    for t in range(horizon):
        delta = max(modulus(widths[t], float(tv_by_all_subsets(true[t, s, a][1],
                                                             empirical[t, s, a][1])), eta)
                    for s, a in product(states, actions))
        gaps = [max(estimated_q[t, s, a] for a in actions)
                - ce([estimated_q[t, s, a] for a in actions], policy, eta) for s in states]
        deltas.append(delta)
        actor_gaps.append(max(gaps))
    value_error_bound = math.fsum(deltas)
    policy_loss_bound = 2 * value_error_bound + math.fsum(actor_gaps)
    max_value_error = max(abs(estimated[0][s] - optimum[0][s]) for s in states)
    max_policy_loss = max(optimum[0][s] - actor_values[0][s] for s in states)
    assert max_value_error <= value_error_bound + 1e-12
    assert 0 <= max_policy_loss <= policy_loss_bound + 1e-12
    root_prior = (0.4, 0.6)
    root_optimum = ce([optimum[0][s] for s in states], root_prior, eta)
    root_actor = ce([actor_values[0][s] for s in states], root_prior, eta)
    assert 0 <= root_optimum - root_actor <= policy_loss_bound + 1e-12
    return {
        "eta": eta, "horizon": horizon, "states_per_stage": len(states),
        "actions_per_state": len(actions), "shared_actor_probabilities": policy,
        "stage_uniform_tv_ce_radii": deltas, "stage_shared_actor_gaps": actor_gaps,
        "maximum_value_error": max_value_error, "value_error_bound": value_error_bound,
        "maximum_policy_loss": max_policy_loss, "policy_loss_bound": policy_loss_bound,
        "root_prior": root_prior, "root_policy_loss": root_optimum - root_actor,
        "kernel_estimation_sampling_claimed": False,
    }


def arithmetic_examples():
    result = []
    for n in (32, 10000):
        distance = tv_radius(4, n, 0.05 / 6)
        stage_radii = [modulus(width, distance, 0.5) for width in (3.0, 2.0, 1.0)]
        # Declared example budgets, not learned residuals measured from a model.
        terminal_error, q_error, value_fit_error, actor_gap = 0.0, 0.002, 0.005, 0.01
        bound = 2 * terminal_error + 2 * math.fsum(stage_radii)
        bound += 2 * 3 * (q_error + value_fit_error) + 3 * actor_gap
        result.append({"sample_count_per_cell": n, "support_size_per_cell": 4,
                       "stochastic_cells": 6, "alpha_total": 0.05, "eta": 0.5,
                       "stage_payoff_widths": [3, 2, 1], "tv_radius": distance,
                       "stage_ce_radii": stage_radii,
                       "assumed_terminal_error": terminal_error,
                       "assumed_stage_q_error": q_error,
                       "assumed_stage_value_fit_error": value_fit_error,
                       "assumed_stage_actor_gap": actor_gap,
                       "policy_loss_bound": bound, "root_total_value_range": 3.0,
                       "vacuous_against_total_range": bound >= 3.0,
                       "measured_from_training": False})
    assert result[0]["vacuous_against_total_range"]
    assert not result[1]["vacuous_against_total_range"]
    return result


def run_checks():
    return {
        "schema": "hepta.ndu.uniform-finite-support.finite-check.v1",
        "date": "2026-12-23", "runtime": "python_stdlib_local_cpu",
        "tv_continuation_grid": verify_tv_continuation_grid(),
        "sharpness": verify_sharpness(),
        "shared_policy_counterexample": shared_policy_counterexample(),
        "sample_reuse_counterexample": reused_target_counterexample(),
        "finite_horizon_shared_actor": finite_horizon_actor_check(),
        "concentration_arithmetic_examples": arithmetic_examples(),
        "claims": {"finite_checks_passed": True, "statistical_coverage_trials": False,
                   "independent_producer_checker": False, "natural_model_training": False,
                   "cloud_execution": False, "outward_numerical_enclosures": False,
                   "native_population_bound_activated": False},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_checks()
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "status": "passed",
                      "ce_grid_comparisons": result["tv_continuation_grid"]["ce_comparisons"],
                      "sharpness_cases": result["sharpness"]["two_atom_equalities"],
                      "arithmetic_policy_bounds": [r["policy_loss_bound"]
                            for r in result["concentration_arithmetic_examples"]]}, sort_keys=True))
