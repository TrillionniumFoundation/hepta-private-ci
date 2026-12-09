#!/usr/bin/env python3
"""Exact finite counterexamples for cell contribution and composition claims.

Uses only Python's standard library. This is a mathematical verification,
not a Hepta training experiment and not a test on user trajectories.
"""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import math


def record(x):
    if isinstance(x, F):
        return {"exact": str(x), "decimal": float(x)}
    if isinstance(x, dict):
        return {k: record(v) for k, v in x.items()}
    if isinstance(x, list):
        return [record(v) for v in x]
    return x


def duplicate_ridge():
    # Population: x is uniform in {-1,1}; y=x. m identical cells output x.
    # Parameter ridge minimizes (1-sum w)^2 + lam sum(w^2).
    # Function ridge minimizes (1-sum w)^2 + lam (sum w)^2.
    lam = F(1)
    rows = []
    for m in (1, 2, 10, 100):
        a_param = F(m) / (m + lam)
        a_function = 1 / (1 + lam)
        per_cell = a_param / m
        # Exact first-order optimum, positive definite Hessian for lam>0.
        assert -2 * (1 - m * per_cell) + 2 * lam * per_cell == 0
        assert -2 * (1 - a_function) + 2 * lam * a_function == 0
        param_mse = (1 - a_param) ** 2
        function_mse = (1 - a_function) ** 2
        param_objective = param_mse + lam * m * per_cell ** 2
        rows.append({"copies": m, "independent_function_rank": 1,
                     "parameter_ridge_prediction_coefficient": a_param,
                     "parameter_ridge_mse": param_mse,
                     "parameter_ridge_objective": param_objective,
                     "function_ridge_prediction_coefficient": a_function,
                     "function_ridge_mse": function_mse,
                     "function_ridge_objective": function_mse + lam * a_function ** 2,
                     "parameter_baseline_equivalent_lambda": lam / m})
        assert function_mse == F(1, 4)
        assert a_param == 1 / (1 + lam / m)
    return rows


def compositional_novelty():
    states = list(product((-1, 1), repeat=3))
    expect = lambda values: sum(values, F(0)) / len(states)
    one = [F(1) for _ in states]
    x1 = [F(x[0]) for x in states]
    x2 = [F(x[1]) for x in states]
    x3 = [F(x[2]) for x in states]
    target = [a * b for a, b in zip(x1, x2)]
    basis = [one, x1, x2]
    for i, u in enumerate(basis):
        for j, v in enumerate(basis):
            assert expect([a * b for a, b in zip(u, v)]) == int(i == j)
    assert all(expect([a * b for a, b in zip(target, h)]) == 0 for h in basis)
    candidates = {"duplicate_x1": x1, "independent_but_irrelevant_x3": x3,
                  "composition_x1_times_x2": target,
                  "nearly_duplicate_with_useful_component":
                  [a + b / 10 for a, b in zip(x1, target)]}
    rows = []
    for name, z in candidates.items():
        coefficients = [expect([a * b for a, b in zip(z, h)]) for h in basis]
        z_perp = [z[t] - sum(c * h[t] for c, h in zip(coefficients, basis))
                  for t in range(len(states))]
        variance = expect([v * v for v in z_perp])
        correlation = expect([a * b for a, b in zip(target, z_perp)])
        beta = correlation / variance if variance else F(0)
        gain = correlation ** 2 / variance if variance else F(0)
        actual_mse = expect([(y - beta * zt) ** 2 for y, zt in zip(target, z_perp)])
        assert actual_mse == 1 - gain
        rows.append({"candidate": name, "new_direction_variance": variance,
                     "residual_correlation": correlation, "coefficient": beta,
                     "risk_before": F(1), "risk_after": actual_mse,
                     "exact_gain": gain})
    assert rows[0]["exact_gain"] == rows[1]["exact_gain"] == 0
    assert rows[2]["exact_gain"] == rows[3]["exact_gain"] == 1
    # Synergy is not submodular: neither raw input suffices for this task,
    # but a composition with access to both inputs computes the target.
    synergy = {"empty": F(0), "only_x1": F(0), "only_x2": F(0), "both_with_product": F(1)}
    return {"uniform_states": len(states), "rows": rows, "synergy_gain": synergy}


def passive_trajectory_nonidentifiability():
    # Teacher always takes a0, so every recorded reward is 0 in both worlds.
    # Unobserved a1 has reward +1 in world A and -1 in world B.
    probabilities = [F(0), F(1, 4), F(1, 2), F(3, 4), F(1)]
    rows = []
    for p in probabilities:
        regret_a, regret_b = 1 - p, p
        assert max(regret_a, regret_b) >= F(1, 2)
        rows.append({"student_probability_a1": p, "regret_A": regret_a,
                     "regret_B": regret_b, "worst_world_regret": max(regret_a, regret_b)})
    return {"logged_teacher_action": "a0", "logged_reward_both_worlds": F(0),
            "rows": rows, "minimax_regret_lower_bound": F(1, 2)}


def repeated_gate_budget():
    # Exact alpha spending, separate from the floating display of Hoeffding radii.
    alpha = F(1, 20)
    kmax = 10000
    spent = sum((alpha / (k * (k + 1)) for k in range(1, kmax + 1)), F(0))
    assert spent == alpha * (1 - F(1, kmax + 1))
    examples = []
    for k in (1, 10, 100):
        ak = alpha / (k * (k + 1))
        n = 10000
        examples.append({"global_attempt": k, "alpha_k": ak, "fresh_iid_pairs": n,
                         "hoeffding_radius_difference_in_minus1_plus1":
                         math.sqrt(2 * math.log(1 / float(ak)) / n)})
    return {"alpha": alpha, "attempts": kmax, "exact_spent": spent,
            "exact_remaining": alpha - spent, "illustrative_radii": examples,
            "assumptions": ["candidate committed before fresh challenge",
                            "independent evaluation units, not repeated correlated trace steps",
                            "bounded normalized utility; globally non-resettable attempt counter",
                            "sample count fixed before seeing that challenge"]}


def recurrent_error_bound():
    # Positive gain matrix with weighted max norm contraction q=3/4.
    # M = [[0,1/2], [1/4,1/2]], row sums are 1/2,3/4.
    M = ((F(0), F(1, 2)), (F(1, 4), F(1, 2)))
    eps = (F(1, 100), F(1, 100))
    det = (1 - M[0][0]) * (1 - M[1][1]) - M[0][1] * M[1][0]
    bounds = (((1 - M[1][1]) * eps[0] + M[0][1] * eps[1]) / det,
              (M[1][0] * eps[0] + (1 - M[0][0]) * eps[1]) / det)
    assert bounds == (F(2, 75), F(1, 30))
    q = max(sum(row) for row in M)
    assert max(bounds) <= max(eps) / (1 - q)
    return {"gain_matrix": [list(x) for x in M], "local_error": list(eps),
            "exact_componentwise_bound": list(bounds), "max_norm_contraction_q": q,
            "coarse_max_norm_bound": max(eps) / (1 - q)}


def main():
    report = {"scope": "Exact mathematical counterexamples; no real-model performance claim",
              "duplicate_ridge": duplicate_ridge(),
              "compositional_novelty": compositional_novelty(),
              "passive_trajectory": passive_trajectory_nonidentifiability(),
              "sequential_admission": repeated_gate_budget(),
              "recurrent_error_bound": recurrent_error_bound()}
    output = Path(__file__).with_name("structural_claims_exact.json")
    output.write_text(json.dumps(record(report), indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"status": "passed", "verification_groups": 5,
                      "artifact": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
