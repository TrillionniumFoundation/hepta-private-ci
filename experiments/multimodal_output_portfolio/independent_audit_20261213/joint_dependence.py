"""Dependence sensitivity of finite two-request recourse tables.

Inputs are rewards C[group, scenario_one, scenario_two]; larger is better.
Both conditional scenario marginals are assumed uniform and correct. Budgets,
observability, and reward calibration are caller obligations. This module never
relaxes a path menu. Randomized robustness assumes one common ex ante joint
law across groups, not an adversary that sees the realized random action.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment, linprog


def validate_payoffs(payoff):
    table = np.asarray(payoff, dtype=float)
    if (table.ndim != 3 or min(table.shape) < 1
            or table.shape[1] != table.shape[2] or not np.isfinite(table).all()):
        raise ValueError("payoff must be finite, nonempty [groups, N, N]")
    return table


def continuation_tables(path_payoffs, group_ids, legal_paths):
    """Maximize only caller-authorized terminal paths within each first group.

    A one-dimensional boolean mask is mandatory. It must already include all
    hard-budget and equal-spend restrictions. Groups without any legal path
    are omitted; an entirely infeasible menu raises instead of being relaxed.
    The common scenario pair is observed before this continuation maximum.
    """
    paths = validate_payoffs(path_payoffs)
    groups, legal = np.asarray(group_ids), np.asarray(legal_paths)
    if groups.shape != (len(paths),) or legal.shape != (len(paths),):
        raise ValueError("group ids and legal mask must match the path count")
    if legal.dtype != np.bool_:
        raise ValueError("legal_paths must be an explicit boolean mask")
    if not legal.any():
        raise ValueError("no legal continuation; budget/menu constraints remain binding")
    labels = np.unique(groups[legal])
    return labels, np.stack([paths[legal & (groups == label)].max(axis=0)
                             for label in labels])


def assignment_extreme(matrix, *, maximize=False):
    """Exact uniform-marginal transport extreme via a permutation assignment."""
    matrix = np.asarray(matrix, dtype=float)
    if (matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]
            or matrix.shape[0] == 0 or not np.isfinite(matrix).all()):
        raise ValueError("assignment payoff must be finite, nonempty, and square")
    rows, columns = linear_sum_assignment(-matrix if maximize else matrix)
    coupling = np.zeros_like(matrix)
    coupling[rows, columns] = 1 / len(rows)
    return float(matrix[rows, columns].mean()), coupling, columns.tolist()


def dependence_bounds(payoff):
    """Per-group independent value and sharp fixed-marginal lower/upper bounds."""
    table = validate_payoffs(payoff)
    lows, highs, lower_assignments, upper_assignments = [], [], [], []
    for matrix in table:
        low, _, lower = assignment_extreme(matrix)
        high, _, upper = assignment_extreme(matrix, maximize=True)
        lows.append(low)
        highs.append(high)
        lower_assignments.append(lower)
        upper_assignments.append(upper)
    independent = table.mean(axis=(1, 2))
    pure = int(np.argmax(lows))
    return {
        "independent_values": independent.tolist(),
        "independent_group": int(np.argmax(independent)),
        "lower_values": lows, "upper_values": highs,
        "lower_assignments": lower_assignments,
        "upper_assignments": upper_assignments,
        "robust_pure_group": pure, "robust_pure_value": lows[pure],
    }


def robust_mixed(payoff, *, tolerance=1e-8):
    """Solve the controller and nature LPs independently, then certify a saddle.

    Controller: maximize mean(u)+mean(v), u_i+v_j <= sum_g w_g C_gij,
    w>=0, sum(w)=1. Nature: minimize t over transport Pi with
    <C_g,Pi><=t for every g. Payoff normalization is a common positive affine
    transform; it does not change either strategy. Reported LP feasibility
    residuals use normalized payoff units plus probability units.
    """
    table = validate_payoffs(payoff)
    if not np.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("tolerance must be finite and positive")
    groups, n, _ = table.shape
    offset = float(table.min())
    with np.errstate(over="ignore"):
        span = float(table.max() - offset)
    if not np.isfinite(span):
        raise ValueError("payoff dynamic range exceeds floating-point support")
    scale = max(1.0, span)
    normalized = (table - offset) / scale

    # One constraint for every joint scenario, and a gauge u[0]=0.
    controller_a = np.zeros((n * n, groups + 2 * n))
    controller_a[:, :groups] = -normalized.reshape(groups, -1).T
    for i in range(n):
        for j in range(n):
            controller_a[i * n + j, groups + i] = 1.0
            controller_a[i * n + j, groups + n + j] = 1.0
    controller_c = np.r_[np.zeros(groups), np.full(2 * n, -1 / n)]
    controller_eq = np.zeros((1, groups + 2 * n))
    controller_eq[0, :groups] = 1.0
    bounds = [(0, None)] * groups + [(None, None)] * (2 * n)
    bounds[groups] = (0, 0)
    controller = linprog(
        controller_c, A_ub=controller_a, b_ub=np.zeros(n * n),
        A_eq=controller_eq, b_eq=[1.0], bounds=bounds, method="highs",
    )
    if not controller.success:
        raise ArithmeticError(f"controller transport-dual LP failed: {controller.message}")

    nature_a = np.c_[normalized.reshape(groups, -1), -np.ones(groups)]
    nature_eq = np.zeros((2 * n, n * n + 1))
    for i in range(n):
        nature_eq[i, i * n:(i + 1) * n] = 1.0
        nature_eq[n + i, i:n * n:n] = 1.0
    nature = linprog(
        np.r_[np.zeros(n * n), 1.0], A_ub=nature_a, b_ub=np.zeros(groups),
        A_eq=nature_eq, b_eq=np.full(2 * n, 1 / n),
        bounds=[(0, None)] * (n * n) + [(None, None)], method="highs",
    )
    if not nature.success:
        raise ArithmeticError(f"nature primal LP failed: {nature.message}")

    weights = controller.x[:groups]
    u, v = controller.x[groups:groups + n], controller.x[groups + n:]
    worst = nature.x[:-1].reshape(n, n)
    blend = np.tensordot(weights, normalized, axes=1)
    response_lower, response, permutation = assignment_extreme(blend)
    at_nature = np.einsum("gij,ij->g", normalized, worst)
    response_upper = float(at_nature.max())
    lower_lp = float(-controller.fun)
    upper_lp = float(nature.fun)
    simplex = float(max(abs(weights.sum() - 1), max(0, -weights.min())))
    marginals = float(max(np.max(np.abs(worst.sum(0) - 1 / n)),
                          np.max(np.abs(worst.sum(1) - 1 / n)), max(0, -worst.min())))
    dual_violation = float(max(0, np.max(u[:, None] + v[None, :] - blend)))
    primal_violation = float(max(0, np.max(at_nature - upper_lp)))
    primal_residual = max(marginals, primal_violation)
    dual_residual = max(simplex, dual_violation)
    gap = response_upper - response_lower
    complementarity = float(max(
        np.max(np.abs(weights * (upper_lp - at_nature))),
        np.max(np.abs(worst * (blend - u[:, None] - v[None, :]))),
    ))
    certificate = max(primal_residual, dual_residual, abs(gap),
                      abs(upper_lp - lower_lp), complementarity)
    if certificate > tolerance:
        raise ArithmeticError(f"joint-dependence LP certificate failed: {certificate}")
    return {
        "weights": weights.tolist(),
        "value": offset + scale * response_lower,
        "lower_bound": offset + scale * response_lower,
        "upper_bound": offset + scale * response_upper,
        "worst_coupling": worst.tolist(),
        "mixture_best_response_coupling": response.tolist(),
        "mixture_best_response_permutation": permutation,
        "group_values_at_worst_coupling": (offset + scale * at_nature).tolist(),
        "transport_dual_u": (offset + scale * u).tolist(),
        "transport_dual_v": (scale * v).tolist(),
        "controller_lp_value": offset + scale * lower_lp,
        "nature_lp_value": offset + scale * upper_lp,
        "primal_residual": primal_residual,
        "dual_residual": dual_residual,
        "simplex_residual": simplex,
        "marginal_residual": marginals,
        "complementarity_residual": complementarity,
        "duality_gap": scale * (upper_lp - lower_lp),
        "saddle_gap": scale * gap,
        "normalized_saddle_gap": gap,
        "normalization": {"offset": offset, "scale": scale},
        "certificate_pass": True,
        "assumption": "One common ex ante coupling, not action-dependent nature",
    }


def analyze_payoffs(payoff):
    table = validate_payoffs(payoff)
    bounds = dependence_bounds(table)
    mixed = robust_mixed(table)
    return {
        "group_count": len(table), "scenarios_per_request": table.shape[1],
        "marginal": "uniform for each request", **bounds, "robust_mixed": mixed,
        "mixed_minus_pure": mixed["value"] - bounds["robust_pure_value"],
        "scope": "Only supplied reward tables and correct conditional marginals; no LLM guarantee",
    }


def run_examples():
    # A constant option wins under independence; either directional option can
    # win under a different joint law with exactly the same two marginals.
    n = 3
    flip = np.stack([3 * np.eye(n), 3 * np.fliplr(np.eye(n)), np.full((n, n), 1.2)])
    laws = {"independent": np.full((n, n), 1 / (n * n)),
            "positive": np.eye(n) / n, "negative": np.fliplr(np.eye(n)) / n}
    flip_values = {name: np.einsum("gij,ij->g", flip, law).tolist()
                   for name, law in laws.items()}
    mixing = np.array([[[2., 0.], [0., 2.]], [[0., 2.], [2., 0.]]])
    return {
        "schema": "hepta-finite-joint-dependence-audit-v1",
        "scope": "Synthetic mathematical examples, not model execution or empirical dependence",
        "action_flip": {"payoff": flip.tolist(), "laws": {k: v.tolist() for k, v in laws.items()},
                        "values": flip_values,
                        "selected_groups": {k: int(np.argmax(v)) for k, v in flip_values.items()},
                        "analysis": analyze_payoffs(flip)},
        "mixed_strategy_gap": {"payoff": mixing.tolist(), "analysis": analyze_payoffs(mixing)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).parent / "results" / "joint_dependence.json")
    args = parser.parse_args()
    result = run_examples()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "schema": result["schema"],
                      "action_flip": result["action_flip"]["selected_groups"],
                      "mixed_minus_pure": result["mixed_strategy_gap"]["analysis"]["mixed_minus_pure"]}))
