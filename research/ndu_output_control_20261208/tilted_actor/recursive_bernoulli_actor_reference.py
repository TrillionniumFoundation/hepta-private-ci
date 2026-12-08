"""Exact PGF, tree-score and cost moments for a harmonic Bernoulli oracle.

Rational identities sum the infinite local retry law analytically. This file
does not sample a tree, call a model, or claim a native conditional-law oracle.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from tilted_actor_path_reference import Dual, ZERO, exact_text, plus, scale


MZERO = ((F(0), F(0)), (F(0), F(0)))


def matrix_plus(*matrices):
    return tuple(
        tuple(sum(m[i][j] for m in matrices) for j in range(2)) for i in range(2)
    )


def matrix_scale(c, matrix):
    return tuple(tuple(c * x for x in row) for row in matrix)


def outer(a, b):
    return tuple(tuple(x * y for y in b) for x in a)


def fixture(index, horizon):
    rows = {}
    for t in range(horizon):
        for x in (0, 1):
            rows[t, x] = {
                "policy": Dual(
                    F(2 + (index + t + x) % 5, 10),
                    (F((-1) ** (t + x), 10), F((-1) ** (index + x), 12)),
                ),
                "high": (
                    F(1 + (index + t + x) % 7, 10),
                    F(3 + (index + t + 2 * x) % 6, 10),
                ),
                "boundary": t > 0 and (index + 2 * t + x) % 11 == 0,
                "payoff": F(10 + (index + t + x) % 11, 10),
            }
    terminal = {(horizon, x): F(10 + (index + 7 * x) % 11, 10) for x in (0, 1)}
    return rows, terminal


def edges(state, row):
    for action in (0, 1):
        probability = row["policy"] if action else 1 - row["policy"]
        score = scale(1 / probability.value, probability.gradient)
        for x in (0, 1):
            k = row["high"][action] if x else 1 - row["high"][action]
            yield probability * k, score, (state[0] + 1, x)


def moment_leaf(c, cost):
    return (cost * (1 - c), cost * c, cost * cost * (1 - c), cost * cost * c)


def moment_row(q, c, expected):
    """Derivatives at z=1 of f1=A1/(1-A0/2), f0=(A0/2)/(1-A0/2).

    A_b(z)=z E f_child,b(z): one current K attempt plus the complete child.
    Tuples are (E[T;B=0], E[T;B=1], E[T^2;B=0], E[T^2;B=1]).
    """
    m0c, m1c, s0c, s1c = expected
    denominator = (1 + q) / 2
    a0, a1 = 1 - q + m0c, q + m1c
    m1 = (a1 + a0 * c / 2) / denominator
    m0 = a0 * (2 - c) / (2 * denominator)
    b0, b1 = s0c + m0c, s1c + m1c
    s1 = m1 + (b1 + b0 * c / 2 + a0 * m1) / denominator
    s0 = m0 + (b0 * (2 - c) / 2 + a0 * m0) / denominator
    assert m0 + m1 == (1 + m0c + m1c) / denominator
    assert s0 + s1 == (1 + 2 * (m0c + m1c) + s0c + s1c + a0 * (m0 + m1)) / denominator
    assert all(v >= 0 for v in (m0, m1, s0, s1))
    return m0, m1, s0, s1


def a_bound(n):
    return F(4, 3) * n**3 + 3 * n**2 - F(n, 3)


def solve(index, horizon):
    rows, terminal = fixture(index, horizon)
    values, statistics, spines = {}, {}, {}
    for state, payoff in list(terminal.items()) + [
        (s, r["payoff"]) for s, r in rows.items() if r["boundary"]
    ]:
        c = 1 / payoff
        values[state] = Dual(payoff)
        statistics[state] = {
            "c": c,
            "s": (ZERO, ZERO),
            "ss": (MZERO, MZERO),
            "K": moment_leaf(c, F(0)),
            "primitive": moment_leaf(c, F(1)),
        }
        spines[state] = ZERO
    checks = 0
    max_score_square = F(0)
    for state in reversed(list(rows)):
        row = rows[state]
        if row["boundary"]:
            continue
        candidates = list(edges(state, row))
        qdual = sum((p / values[child] for p, _, child in candidates), Dual(F(0)))
        values[state] = F(1, 2) + F(1, 2) / qdual
        q, denominator = qdual.value, (1 + qdual.value) / 2
        c = q / denominator
        assert c == 1 / values[state].value and F(1, 2) <= q <= 1
        v = [ZERO, ZERO]
        second = [MZERO, MZERO]
        expected_cost = {name: [F(0)] * 4 for name in ("K", "primitive")}
        for probability, score, child in candidates:
            p, child_record = probability.value, statistics[child]
            max_score_square = max(max_score_square, sum(x * x for x in score))
            for b in (0, 1):
                cb = child_record["c"] if b else 1 - child_record["c"]
                sb = child_record["s"][b]
                v[b] = plus(v[b], scale(p, plus(scale(cb, score), sb)))
                second[b] = matrix_plus(
                    second[b],
                    matrix_scale(
                        p,
                        matrix_plus(
                            matrix_scale(cb, outer(score, score)),
                            outer(score, sb),
                            outer(sb, score),
                            child_record["ss"][b],
                        ),
                    ),
                )
            for name in expected_cost:
                expected_cost[name] = [
                    x + p * y
                    for x, y in zip(
                        expected_cost[name], child_record[name], strict=True
                    )
                ]
        assert plus(v[0], v[1]) == ZERO
        score1 = scale(1 / denominator, plus(v[1], scale(c / 2, v[0])))
        score0 = scale((2 - c) / (2 * denominator), v[0])
        assert plus(score0, score1) == ZERO
        assert score1 == (1 / values[state]).gradient
        covariance1 = matrix_scale(
            1 / denominator,
            matrix_plus(
                second[1],
                matrix_scale(c / 2, second[0]),
                matrix_scale(
                    F(1, 2), matrix_plus(outer(v[0], score1), outer(score1, v[0]))
                ),
            ),
        )
        covariance0 = matrix_scale(
            1 / denominator,
            matrix_plus(
                matrix_scale((2 - c) / 2, second[0]),
                matrix_scale(
                    F(1, 2), matrix_plus(outer(v[0], score0), outer(score0, v[0]))
                ),
            ),
        )
        statistics[state] = {
            "c": c,
            "s": (score0, score1),
            "ss": (covariance0, covariance1),
            **{name: moment_row(q, c, value) for name, value in expected_cost.items()},
        }
        h = horizon - state[0]
        for name, height in (("K", h), ("primitive", h + 1)):
            m0, m1, second0, second1 = statistics[state][name]
            assert (m0 + m1) / c <= 2 * height
            assert (second0 + second1) / c <= a_bound(height)
        spines[state] = ZERO
        for probability, score, child in candidates:
            spines[state] = plus(
                spines[state],
                scale(
                    probability.value * statistics[child]["c"] / q,
                    plus(score, spines[child]),
                ),
            )
        checks += 1
    root = statistics[0, 0]
    c = root["c"]
    gradient = scale(-1 / c, root["s"][1])
    assert gradient == scale(1 / values[0, 0].value, values[0, 0].gradient)
    score_second = sum(root["ss"][1][i][i] for i in range(2)) / c
    assert score_second >= sum(x * x for x in gradient)
    assert score_second <= max_score_square * root["K"][3] / c
    cost_records = {}
    for name, height in (("K", horizon), ("primitive", horizon + 1)):
        m0, m1, second0, second1 = root[name]
        all_queries_mean = (m0 + m1) / c
        all_queries_second = (second0 + second1 + 2 * m0 * all_queries_mean) / c
        bound = a_bound(height) + 8 * height * height
        assert all_queries_mean <= 2 * height and all_queries_second <= bound
        assert second1 / c <= a_bound(height)
        cost_records[name] = {
            "all_failed_and_success_queries_mean": exact_text(all_queries_mean),
            "all_queries_second_moment": exact_text(all_queries_second),
            "successful_tree_second_moment": exact_text(second1 / c),
            "mean_upper": 2 * height,
            "all_queries_second_moment_upper": exact_text(bound),
        }
    return {
        "index": index,
        "horizon": horizon,
        "root_reciprocal": exact_text(c),
        "actor_log_utility_gradient": list(map(exact_text, gradient)),
        "successful_tree_score_second_moment": exact_text(score_second),
        "cost": cost_records,
        "wrong_success_spine_gradient": list(
            map(exact_text, scale(F(-1), spines[0, 0]))
        ),
        "spine_counterexample": gradient != scale(F(-1), spines[0, 0]),
        "recursive_row_checks": checks,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = [solve(index, horizon) for horizon in range(6) for index in range(6)]
    record = {
        "schema": "hepta.harmonic-actor.recursive-Bernoulli-pgf-reference.v1",
        "status": "passed",
        "cases": results,
        "counts": {
            "finite_models": len(results),
            "horizons": list(range(6)),
            "recursive_row_checks": sum(r["recursive_row_checks"] for r in results),
            "wrong_spine_counterexamples": sum(
                r["spine_counterexample"] for r in results
            ),
        },
        "scope": {
            "random_draws": 0,
            "neural_calls": 0,
            "optimizer_updates": 0,
            "infinite_retry_law_summed_by_exact_PGF_identities": True,
            "native_conditional_posterior_oracle_qualified": False,
            "fixed_generator_fixed_STOP_fixed_positive_terminal_utility": True,
            "hard_cap_unbiasedness_claimed": False,
        },
    }
    with args.output.open("x") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                "status": record["status"],
                "counts": record["counts"],
                "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            }
        )
    )
