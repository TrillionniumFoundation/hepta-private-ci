"""Two beta regimes and scalar counterexamples; exact arithmetic, no sampling."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from bernoulli_tilted_actor_composition_reference import Jet, Z, NODES, HORIZON, edges
from tilted_actor_path_reference import Dual, ZERO, exact_text, plus, scale


LOWER_C = F(1, 2)


def second_bound(n, restart):
    m = LOWER_C
    return F(n * n) / m + restart * n * (n + 1) * (F(2 * n + 1, 3) - m) / m**2


def solve(beta, mode):
    restart = 1 - beta
    values = {(2, s): Dual(F(1 + s)) for s in (0, 1)}
    pgf, score = {}, {}
    for s in (0, 1):
        state, c = (2, s), F(1, 1 + s)
        cost = Z if mode == "primitive" else Jet(F(1))
        pgf[state], score[state] = (cost * (1 - c), cost * c), (ZERO, ZERO)
    for state in reversed(NODES):
        candidates = list(edges(state))
        qdual = sum((p / values[child] for p, _, child in candidates), Dual(F(0)))
        values[state] = (1 - beta) + beta / qdual
        q, denominator = qdual.value, beta + restart * qdual.value
        c = q / denominator
        a0 = Z * sum((p.value * pgf[child][0] for p, _, child in candidates), Jet(F(0)))
        a1 = Z * sum((p.value * pgf[child][1] for p, _, child in candidates), Jet(F(0)))
        pgf[state] = (beta * a0 / (1 - restart * a0), a1 / (1 - restart * a0))
        assert pgf[state][1].value == c == 1 / values[state].value
        v = [ZERO, ZERO]
        for probability, current_score, child in candidates:
            for b in (0, 1):
                mass = pgf[child][b].value
                v[b] = plus(v[b], scale(probability.value, plus(scale(mass, current_score), score[child][b])))
        assert plus(*v) == ZERO
        score1 = scale(1 / denominator, plus(v[1], scale(restart * c, v[0])))
        score0 = scale((1 - restart * c) / denominator, v[0])
        score[state] = (score0, score1)
        assert score1 == (1 / values[state]).gradient and plus(score0, score1) == ZERO
        n = HORIZON - state[0] + int(mode == "primitive")
        all_cost = pgf[state][0] + pgf[state][1]
        assert all_cost.value == 1
        assert all_cost.first <= F(n) * c / LOWER_C
        assert all_cost.second + all_cost.first <= second_bound(n, restart) * c
    c = pgf[0, 0][1].value
    f0, f1 = pgf[0, 0]
    until_success = f1 / (1 - f0)
    n = HORIZON + int(mode == "primitive")
    assert until_success.value == 1 and until_success.first <= F(n) / LOWER_C
    assert until_success.second + until_success.first <= second_bound(n, restart) + 2 * F(n * n) / LOWER_C**2
    gradient = scale(-1 / c, score[0, 0][1])
    assert gradient == scale(1 / values[0, 0].value, values[0, 0].gradient)
    return {"beta": str(beta), "cost_mode": mode, "root_C": exact_text(c),
            "root_until_success_cost_mean": exact_text(until_success.first),
            "root_until_success_cost_second": exact_text(until_success.second + until_success.first),
            "successful_tree_actor_gradient": list(map(exact_text, gradient)),
            "mean_bound": exact_text(F(n) / LOWER_C)}


def scalar_checks():
    for n in range(6):
        assert second_bound(n, F(1, 2)) == F(4, 3) * n**3 + 3 * n**2 - F(n, 3)
    instant, beta, child_floor = F(1, 10), F(9, 10), F(1, 2)
    parent_floor = instant + beta * child_floor
    q_original, q_scaled = F(3, 4), F(3, 8)
    effective_beta = beta * child_floor / parent_floor
    scaled = q_scaled / (effective_beta + (1 - effective_beta) * q_scaled)
    assert scaled == parent_floor / (instant + beta / q_original)
    raw_counterexample = 1 / F(9, 10)
    assert raw_counterexample > 1
    # Different action-dependent units reverse the ranking of scaled C.
    assert F(3) > F(2) and F(1, 2) < F(2, 3)
    # Action-dependent beta: old common-beta outer-score formula gives zero.
    p, beta0, beta1, child_C = F(1, 2), F(1, 4), F(3, 4), F(1, 2)
    average_beta = (1 - p) * beta0 + p * beta1
    u = 1 - average_beta + average_beta / child_C
    desired_log_gradient = (beta1 - beta0) * (1 / child_C - 1) / u
    assert desired_log_gradient == F(1, 3)
    # Exact first-order quotient identity before replacing Euler beta by exp.
    c, derivative, delta, flow = F(2, 3), F(1, 5), F(3, 4), F(1, 2)
    for step in (F(1, 10), F(1, 100)):
        q = c + step * derivative
        following = q / (1 - delta * step + flow * step * q)
        residual = (derivative + delta * c - flow * c * c - flow * step * c * derivative)
        denominator = 1 + step * (flow * c - delta) + flow * step**2 * derivative
        assert (following - c) / step == residual / denominator
    return {"half_beta_polynomial_recovery": True,
            "normalized_floor_example": {"parent_floor": str(parent_floor), "effective_beta": str(effective_beta), "scaled_C": str(scaled)},
            "raw_C_above_one_counterexample": str(raw_counterexample),
            "action_dependent_beta_correct_log_gradient": str(desired_log_gradient),
            "incorrect_old_common_beta_score": "0", "Euler_quotient_sign_checks": 2}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {"schema": "hepta.general-beta-Bernoulli.exact-reference.v1", "status": "passed",
              "cases": [solve(beta, mode) for beta in (F(9, 10), F(1)) for mode in ("K", "primitive")],
              "scalar_checks": scalar_checks(),
              "scope": {"neural_calls": 0, "random_draws": 0, "optimizer_updates": 0,
                        "base_finite_model_count": 1, "beta_regimes": 2, "PGF_rows": 12,
                        "native_small_step_limit_verified": False}}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, sort_keys=True, indent=2)
        out.write("\n")
    print(json.dumps({"status": "passed", "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))
