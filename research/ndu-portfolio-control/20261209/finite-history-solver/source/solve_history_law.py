"""Float proposals and rigorous gaps for the exact deployed history policy."""

from fractions import Fraction
import hashlib
import math

import numpy as np

from certified_intervals import Interval, exp_scalar, log_interval, log_scalar
from history_model import require


def scalar_soft_min(values, reference, temperature):
    require(
        len(values) == len(reference) and values and temperature > 0,
        "Invalid exact soft-min population",
    )
    if len(values) == 1:
        require(reference[0] == 1, "Forced action reference is not one")
        return Interval(values[0])
    shift = min(values)
    total = sum(
        (
            weight * exp_scalar(-(value - shift) / temperature)
            for value, weight in zip(values, reference)
        ),
        Interval(0),
    )
    require(total.lo > 0, "Strict positive soft-min denominator not enclosed")
    return shift - temperature * log_interval(total)


def backward_bound(model, terminal, soft):
    require(len(terminal) == len(model.terminals), "Incomplete linear terminal reward")
    values, trace = {}, {}
    for node in reversed(model.nodes):
        q = []
        for action in node.actions:
            continuation = (
                terminal[action.terminal]
                if action.terminal is not None
                else sum(
                    (
                        probability * values[child]
                        for child, probability in action.transitions
                    ),
                    Interval(0),
                )
            )
            q.append(model.cost_coefficient * action.cost + continuation)
        if soft:
            reference = tuple(action.reference for action in node.actions)
            low = scalar_soft_min(
                [value.lo for value in q], reference, model.temperature
            )
            high = scalar_soft_min(
                [value.hi for value in q], reference, model.temperature
            )
            current = Interval(low.lo, high.hi)
        else:
            current = Interval(
                min(value.lo for value in q), min(value.hi for value in q)
            )
        values[node.key] = current
        trace[node.key] = {
            "key": node.key,
            "depth": node.depth,
            "value": current.record(),
            "action_q": [
                {
                    "name": action.name,
                    "reference": str(action.reference),
                    "value": value.record(),
                }
                for action, value in zip(node.actions, q)
            ],
        }
    root = values[model.root] + model.cost_coefficient * model.initial_cost
    return root, [trace[node.key] for node in model.nodes]


def entropy_bound(model, policy, occupancy):
    entropy = Interval(0)
    terms = 0
    for node in model.nodes:
        for action, probability in zip(node.actions, policy[node.key]):
            mass = occupancy[node.key] * probability
            if mass and probability != action.reference:
                entropy += mass * log_scalar(probability / action.reference)
                terms += 1
    require(entropy.hi >= 0, "Trajectory KL has negative interval upper bound")
    return Interval(max(Fraction(), entropy.lo), entropy.hi), terms


def propose(model, kernel, maximum_updates, residual_l1_stop):
    require(
        type(maximum_updates) is int
        and maximum_updates >= 0
        and type(residual_l1_stop) is float
        and residual_l1_stop > 0,
        "Invalid fixed proposal schedule",
    )
    require(
        kernel.labels == model.terminals + ("target-mean",), "Mean basis order differs"
    )
    gram = kernel.float_midpoint()
    coefficient = np.zeros(kernel.size, dtype=np.float64)
    target = np.zeros(kernel.size, dtype=np.float64)
    target[-1] = 1.0
    step = 1.0 / (2.0 + 4.0 * float(kernel.bound_square / model.temperature))
    history = []
    for iteration in range(maximum_updates + 1):
        linear_terminal = 2.0 * (gram @ coefficient)[:-1]
        policy, inner_float = model.float_soft_policy(linear_terminal)
        terminal, cost = model.float_flow(policy)
        vector = np.asarray(terminal + [0.0], dtype=np.float64)
        residual = vector - target - coefficient
        l1 = float(np.sum(np.abs(residual)))
        require(
            np.all(np.isfinite(coefficient))
            and math.isfinite(l1)
            and math.isfinite(inner_float),
            "Float proposal became nonfinite",
        )
        history.append(
            {
                "iteration": iteration,
                "residual_coefficient_l1_float": l1,
                "inner_value_float": inner_float,
                "expected_cost_float": cost,
                "coefficient_binary64_sha256": hashlib.sha256(
                    coefficient.tobytes()
                ).hexdigest(),
            }
        )
        if l1 <= residual_l1_stop or iteration == maximum_updates:
            break
        coefficient = coefficient + (2.0 * step) * residual
    table = model.quantize(policy)
    exact = tuple(Fraction(float(value)) for value in coefficient)
    return (
        table,
        exact,
        {
            "kind": "float_proposal_only_final_integer_policy_is_recertified",
            "step_float_hex": step.hex(),
            "maximum_updates": maximum_updates,
            "residual_coefficient_l1_stop": residual_l1_stop,
            "proposal_stop_reached": history[-1]["residual_coefficient_l1_float"]
            <= residual_l1_stop,
            "updates": history[-1]["iteration"],
            "history": history,
            "coefficient_binary64_hex": [float(value).hex() for value in coefficient],
            "coefficient_exact_rationals": [str(value) for value in exact],
            "float_Gram_midpoint_is_not_the_certificate": True,
        },
    )


def certify(model, kernel, table, coefficient):
    require(
        kernel.labels == model.terminals + ("target-mean",), "Mean basis order differs"
    )
    require(
        len(coefficient) == kernel.size
        and all(isinstance(value, Fraction) for value in coefficient),
        "The final dual point must be exact",
    )
    policy = model.decode_integer_policy(table)
    terminal, cost, occupancy, flows = model.exact_flow(policy)
    mean = tuple(terminal) + (Fraction(),)
    difference = list(mean)
    difference[-1] -= 1
    entropy, entropy_terms = entropy_bound(model, policy, occupancy)
    risk = kernel.squared_norm(difference)
    objective_zero = risk + model.cost_coefficient * cost
    objective = objective_zero + model.temperature * entropy
    linear_terminal = [
        2 * kernel.with_basis(coefficient, i) for i in range(len(terminal))
    ]
    inner, soft_trace = backward_bound(model, linear_terminal, soft=True)
    dual = (
        inner
        - 2 * kernel.with_basis(coefficient, kernel.size - 1)
        - kernel.squared_norm(coefficient)
    )
    gap = objective.hi - dual.lo
    require(gap >= 0, "The primal upper bound is below the dual lower bound")
    residual = kernel.squared_norm([a - b for a, b in zip(difference, coefficient)])
    inner_candidate = (
        2 * kernel.bilinear(coefficient, mean)
        + model.cost_coefficient * cost
        + model.temperature * entropy
        - inner
    )
    identity = objective - dual - residual - inner_candidate
    require(
        identity.contains(0) and inner_candidate.hi >= 0,
        "Residual plus true inner-gap identity is not enclosed",
    )
    original_terminal = [
        2 * kernel.with_basis(difference, i) for i in range(len(terminal))
    ]
    original_oracle, oracle_trace = backward_bound(model, original_terminal, soft=False)
    original_candidate_linear = (
        2 * kernel.bilinear(difference, mean) + model.cost_coefficient * cost
    )
    original_gap = original_candidate_linear.hi - original_oracle.lo
    require(original_gap >= 0, "Unregularized convex oracle gap is negative")
    radius, radius_squares = kernel.candidate_terminal_radius(terminal)
    # Every path has at most one action at each strict DAG depth. Summing the
    # largest log(1/min reference) over all depths is conservative and complete.
    by_depth = {}
    for node in model.nodes:
        smallest = min(action.reference for action in node.actions)
        by_depth[node.depth] = min(by_depth.get(node.depth, Fraction(1)), smallest)
    entropy_max = sum(
        (log_scalar(1 / value) for value in by_depth.values()), Interval(0)
    )
    original_from_regularized = gap + model.temperature * entropy_max.hi
    return {
        "schema": "hepta.general-history-law.certificate.v1",
        "status": "valid_gap_bound_not_automatic_convergence_or_neural_qualification",
        "model_nodes": len(model.nodes),
        "terminal_mean_count": len(terminal),
        "all_nodes_including_zero_occupancy_retained": True,
        "positive_occupancy_nodes": sum(value > 0 for value in occupancy.values()),
        "exact_terminal_weights": [str(value) for value in terminal],
        "exact_expected_service_cost": str(cost),
        "exact_dual_coefficients": [str(value) for value in coefficient],
        "trajectory_KL": entropy.record(),
        "nonzero_entropy_terms": entropy_terms,
        "proper_risk": risk.record(),
        "unregularized_objective": objective_zero.record(),
        "regularized_objective": objective.record(),
        "dual_objective": dual.record(),
        "regularized_global_gap_upper": str(gap),
        "regularized_global_gap_float_diagnostic": float(gap),
        "squared_feature_residual": residual.record(),
        "actual_inner_candidate_gap": inner_candidate.record(),
        "gap_identity_encloses_zero": True,
        "unregularized_linear_oracle": original_oracle.record(),
        "unregularized_global_gap_upper": str(original_gap),
        "unregularized_global_gap_float_diagnostic": float(original_gap),
        "unregularized_gap_from_regularized_certificate": str(
            original_from_regularized
        ),
        "reference_entropy_upper": entropy_max.record(),
        "candidate_terminal_radius": radius.record(),
        "candidate_radius_square_by_terminal": [
            value.record() for value in radius_squares
        ],
        "target_mean_perturbation_rule": "For the same true dynamics, terminal means, class, lambda, tau and reference: gap <= approximate-target gap + 2*e_q*candidate_radius. Empirical dynamics and terminal mean errors remain separate.",
        "Gram_PSD_scope": kernel.psd_scope,
        "Gram_contract": kernel.contract,
        "flows": flows,
        "complete_soft_DP": soft_trace,
        "complete_original_linear_DP": oracle_trace,
        "new_neural_calls": 0,
        "new_autograd_calls": 0,
        "new_model_optimizer_steps": 0,
        "new_media_calls": 0,
        "true_neural_dynamics_error_certified": False,
        "full_continuous_state_policy_class_optimality_claimed": False,
    }
