"""A single two-step law: exact oracle/race composition and joint cost PGFs.

No trees or neural models are sampled. Internal retry series are summed as
rational probability generating functions, with independent fresh outer futures.
"""

import argparse
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from tilted_actor_path_reference import Dual, ZERO, exact_text, plus, scale


@dataclass(frozen=True)
class Jet:
    value: F
    first: F = F(0)
    second: F = F(0)

    @staticmethod
    def lift(x):
        return x if isinstance(x, Jet) else Jet(F(x))

    def __add__(self, other):
        other = self.lift(other)
        return Jet(self.value + other.value, self.first + other.first, self.second + other.second)

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.value, -self.first, -self.second)

    def __sub__(self, other):
        return self + -self.lift(other)

    def __rsub__(self, other):
        return self.lift(other) + -self

    def __mul__(self, other):
        other = self.lift(other)
        return Jet(self.value * other.value, self.first * other.value + self.value * other.first,
                   self.second * other.value + 2 * self.first * other.first + self.value * other.second)

    __rmul__ = __mul__

    def reciprocal(self):
        return Jet(1 / self.value, -self.first / self.value**2,
                   2 * self.first**2 / self.value**3 - self.second / self.value**2)

    def __truediv__(self, other):
        return self * self.lift(other).reciprocal()

    def __rtruediv__(self, other):
        return self.lift(other) * self.reciprocal()


Z = Jet(F(1), F(1))
HORIZON = 2
NODES = ((0, 0), (1, 0), (1, 1))


def edges(state):
    t, s = state
    alpha = Dual(F(2, 5), (F(1, 10), F(0))) if t == 0 else Dual(F(1 + s, 3), (F(0), F(1, 10)))
    for action, p in ((0, 1 - alpha), (1, alpha)):
        child = (t + 1, action if t == 0 else (action + s) % 2)
        yield p, scale(1 / p.value, p.gradient), child


def a_bound(n):
    return F(4, 3) * n**3 + 3 * n**2 - F(n, 3)


def row_second_bound(d):
    return a_bound(d) + 8 * d * d + 16 * d + 6


def solve(cost_mode):
    values = {(2, s): Dual(F(1 + s)) for s in (0, 1)}
    oracle, outer_cost, gradient, score_second, live_count = {}, {}, {}, {}, {}
    for s in (0, 1):
        state, c = (2, s), F(1, 1 + s)
        leaf_cost = Z if cost_mode == "primitive" else Jet(F(1))
        oracle[state] = (leaf_cost * (1 - c), leaf_cost * c)
        outer_cost[state], gradient[state], score_second[state] = Jet(F(1)), ZERO, F(0)
        live_count[state] = (F(0), F(0))
    rows, max_score_square = [], F(0)
    for state in reversed(NODES):
        candidates = list(edges(state))
        qdual = sum((p / values[child] for p, _, child in candidates), Dual(F(0)))
        values[state] = F(1, 2) + F(1, 2) / qdual
        q, kappa = qdual.value, 1 / (1 + qdual.value)
        a0 = Z * sum((p.value * oracle[child][0] for p, _, child in candidates), Jet(F(0)))
        a1 = Z * sum((p.value * oracle[child][1] for p, _, child in candidates), Jet(F(0)))
        oracle[state] = ((a0 / 2) / (1 - a0 / 2), a1 / (1 - a0 / 2))
        assert oracle[state][1].value == 1 / values[state].value
        # The successful candidate may kill (RACE) or return an ALIVE edge.
        factor = 1 / (1 - a0) - F(1, 2) / (1 - a0 / 2)
        killed = (a1 / 2) / (1 - a0 / 2)
        marked_edges = [(Z * p.value * oracle[child][1] * factor, score, child, p)
                        for p, score, child in candidates]
        row_pgf = killed + sum((pgf for pgf, _, _, _ in marked_edges), Jet(F(0)))
        assert row_pgf == a1 / (1 - a0) and row_pgf.value == 1
        assert killed.value == 1 - kappa
        d = HORIZON - state[0]
        assert row_pgf.first <= (2 * (d + 1) if cost_mode == "primitive" else 2 * d)
        assert row_pgf.second + row_pgf.first <= row_second_bound(d)
        outer_cost[state], gradient[state], score_second[state] = killed, ZERO, F(0)
        count_mean = count_second = F(0)
        for pgf, score, child, p in marked_edges:
            probability = pgf.value
            assert probability == kappa * p.value / (q * values[child].value)
            # Multiplication requires a FRESH outer continuation, not the
            # successful internal query's already conditioned future tree.
            outer_cost[state] += pgf * outer_cost[child]
            reward = scale(F(-1), score)
            gradient[state] = plus(gradient[state], scale(probability, plus(reward, gradient[child])))
            square = sum(x * x for x in score)
            max_score_square = max(max_score_square, square)
            score_second[state] += probability * (square + 2 * sum(a * b for a, b in zip(reward, gradient[child], strict=True)) + score_second[child])
            child_mean, child_second = live_count[child]
            count_mean += probability * (1 + child_mean)
            count_second += probability * (1 + 2 * child_mean + child_second)
        live_count[state] = (count_mean, count_second)
        assert outer_cost[state].value == 1
        desired = scale(1 / values[state].value, values[state].gradient)
        assert gradient[state] == desired
        rows.append({"state": list(state), "row_cost_mean": exact_text(row_pgf.first),
                     "row_cost_second_moment": exact_text(row_pgf.second + row_pgf.first),
                     "row_cost_second_upper": exact_text(row_second_bound(d)),
                     "alive_probability": exact_text(kappa)})
    root = (0, 0)
    total = outer_cost[root]
    assert total.first <= (6 * (HORIZON + 1) if cost_mode == "primitive" else 6 * HORIZON)
    assert total.second + total.first <= 30 * row_second_bound(HORIZON)
    assert live_count[root][1] <= min(F(10), F(HORIZON**2))
    assert score_second[root] <= 10 * max_score_square
    assert score_second[root] >= sum(x * x for x in gradient[root])
    return {"cost_mode": cost_mode, "rows": rows,
            "log_utility_gradient": list(map(exact_text, gradient[root])),
            "outer_edge_count_mean": exact_text(live_count[root][0]),
            "outer_edge_count_second_moment": exact_text(live_count[root][1]),
            "gradient_second_moment": exact_text(score_second[root]),
            "uniform_score_square_bound": exact_text(max_score_square),
            "all_internal_and_outer_cost_mean": exact_text(total.first),
            "all_internal_and_outer_cost_second_moment": exact_text(total.second + total.first),
            "cost_second_upper": exact_text(30 * row_second_bound(HORIZON))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    modes = [solve(mode) for mode in ("K", "primitive")]
    assert modes[0]["log_utility_gradient"] == modes[1]["log_utility_gradient"]
    result = {"schema": "hepta.Bernoulli-tilted-actor.composition-pgf.v1", "status": "passed",
              "models": 1, "horizon": HORIZON, "modes": modes,
              "scope": {"neural_calls": 0, "random_draws": 0, "optimizer_updates": 0,
                        "native_conditional_oracle_qualified": False,
                        "hard_cap_distribution_sampled": False,
                        "retry_laws_analytically_summed": True,
                        "inner_oracle_scores_added_to_gradient": False,
                        "outer_futures_independent_of_internal_query_trees": True,
                        "reference_dependency_sha256": hashlib.sha256(Path(__file__).with_name("tilted_actor_path_reference.py").read_bytes()).hexdigest()}}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, sort_keys=True, indent=2)
        out.write("\n")
    print(json.dumps({"status": "passed", "model_count": 1, "marked_PGF_rows": 6,
                      "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))
