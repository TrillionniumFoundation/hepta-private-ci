#!/usr/bin/env python3
"""Independent finite counterexamples; does not import the original reference."""

import argparse
import ast
from fractions import Fraction as F
from itertools import permutations
import json
from pathlib import Path


def tv(left, right):
    return sum(abs(a - b) for a, b in zip(left, right)) / 2


def tilt(probabilities, factors):
    masses = [p * l for p, l in zip(probabilities, factors)]
    z = sum(masses)
    if z <= 0:
        raise ValueError("undefined conditioning event")
    return tuple(v / z for v in masses)


def audit(source):
    # Four explicit paths (X0,X1): 00,01,10,11. No forward-filter helper.
    marginal_checks = 0
    strict_projection_cases = 0
    for p1 in (F(1, 5), F(2, 5), F(3, 5), F(4, 5)):
        for stay0 in (F(1, 4), F(1, 2), F(3, 4)):
            for stay1 in (F(1, 4), F(1, 2), F(3, 4)):
                path_p = ((1 - p1) * stay0, (1 - p1) * (1 - stay0),
                          p1 * (1 - stay1), p1 * stay1)
                for lo, hi, root in ((F(1, 10), F(4, 10), 2),
                                     (F(1, 10), F(9, 10), 3),
                                     (F(2, 10), F(8, 10), 2),
                                     (F(1, 5), F(4, 5), 2)):
                    path_q = tilt(path_p, (lo, lo, hi, hi))
                    p_now = (path_p[0] + path_p[2], path_p[1] + path_p[3])
                    q_now = (path_q[0] + path_q[2], path_q[1] + path_q[3])
                    path_distance, marginal_distance = tv(path_p, path_q), tv(p_now, q_now)
                    assert marginal_distance <= path_distance <= F(root - 1, root + 1)
                    strict_projection_cases += int(marginal_distance < path_distance)
                    marginal_checks += 1

    sharp_p = (F(3, 4), F(1, 4))
    sharp_q = tilt(sharp_p, (F(1, 10), F(9, 10)))
    assert tv(sharp_p, sharp_q) == F(1, 2)
    mixed_p = (F(3, 8), F(3, 8), F(1, 8), F(1, 8))
    mixed_q = tilt(mixed_p, (F(1, 10), F(1, 10), F(9, 10), F(9, 10)))
    assert tv(mixed_p, mixed_q) == F(1, 2)
    assert mixed_q[0] + mixed_q[2] == mixed_q[1] + mixed_q[3] == F(1, 2)

    fair = (F(1, 2), F(1, 2))
    # A private signal governs the action; merely freezing its value is not do(A).
    action_conditioned = tilt(fair, (F(1, 10), F(9, 10)))
    assert action_conditioned == (F(1, 10), F(9, 10))
    assert tv(action_conditioned, fair) == F(2, 5)
    # Arrival order may carry exactly the same hidden-state likelihood.
    arrival_conditioned = tilt(fair, (F(9, 10), F(1, 10)))
    assert tv(arrival_conditioned, fair) == F(2, 5)

    # Both sensor marginals are 1/2 in both states, but correlation depends on X.
    joint_likelihood = (F(9, 20), F(1, 20))
    joint_posterior = tilt(fair, joint_likelihood)
    marginal_product_posterior = tilt(fair, (F(1, 4), F(1, 4)))
    assert joint_posterior == (F(9, 10), F(1, 10))
    assert tv(joint_posterior, marginal_product_posterior) == F(2, 5)

    # Valid likelihood product, range ratio 4*9=36, exact sharp bound 5/7.
    product_p = (F(6, 7), F(1, 7))
    product_q = tilt(product_p, (F(1, 100), F(36, 100)))
    assert tv(product_p, product_q) == F(5, 7)
    # Opposing factors can make the product bound loose without invalidating it.
    cancelling_q = tilt(fair, (F(9, 100), F(9, 100)))
    assert cancelling_q == fair

    zero_floor_cases = []
    for denominator in (2, 10, 100, 1000):
        p = (F(denominator - 1, denominator), F(1, denominator))
        q = tilt(p, (F(0), F(1)))
        assert tv(p, q) == F(denominator - 1, denominator)
        zero_floor_cases.append(tv(p, q))
    try:
        tilt(fair, (F(0), F(0)))
    except ValueError:
        zero_evidence_rejected = True
    else:
        raise AssertionError("zero evidence normalized")

    # Independent static coverage accounting for the frozen original program.
    tree = ast.parse(source.read_text())
    oracle = next(node for node in tree.body
                  if isinstance(node, ast.FunctionDef) and node.name == "trajectory_oracle")
    calls = sorted({node.func.id for node in ast.walk(oracle)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)})
    assert "materialize" not in calls and "advance" not in calls
    prefix_sets = set()
    inversions = 0
    orders = set(permutations((0, 1, 0, 2, 3, 1)))
    occurred = (0, 1, 1, 2)
    for order in orders:
        unique = set()
        first_seen_times = []
        for idx in order:
            if idx not in unique:
                first_seen_times.append(occurred[idx])
            unique.add(idx)
            prefix_sets.add(frozenset(unique))
        inversions += int(any(a > b for a, b in zip(first_seen_times, first_seen_times[1:])))
    return {
        "schema": "hepta.cell.event-confluence-independent-audit.v1",
        "scope": "local exact counterexample audit; original qualify.py not imported or modified",
        "marginal_projection_checks": marginal_checks,
        "strict_projection_cases": strict_projection_cases,
        "global_sharp_bound": F(1, 2),
        "complete_mixing_current_marginal_error": F(0),
        "action_selection_bias_tv": tv(action_conditioned, fair),
        "informative_arrival_bias_tv": tv(arrival_conditioned, fair),
        "correlated_sensor_product_tv": tv(joint_posterior, marginal_product_posterior),
        "valid_product_sharp_bound": F(5, 7),
        "zero_floor_tv_examples": zero_floor_cases,
        "zero_evidence_rejected": zero_evidence_rejected,
        "frozen_original_coverage": {
            "oracle_direct_function_calls": calls,
            "latent_paths_per_oracle_call": 16,
            "arrival_orders": len(orders),
            "orders_with_first_seen_occurrence_inversion": inversions,
            "unique_nonempty_prefix_evidence_sets": len(prefix_sets),
            "distinct_fixed_markov_parameterizations_in_confluence_panel": 1,
            "distinct_numerical_models_claimed": False,
            "production_queue_or_owner_executed": False,
        },
        "requires_theory_addendum": "transport/sampling timing must be non-informative conditional on included evidence, or modeled as evidence",
        "agentd_qualified": False,
        "native_hia_executed": False,
        "rsi_demonstrated": False,
    }


def safe(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {k: safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = safe(audit(args.source))
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
