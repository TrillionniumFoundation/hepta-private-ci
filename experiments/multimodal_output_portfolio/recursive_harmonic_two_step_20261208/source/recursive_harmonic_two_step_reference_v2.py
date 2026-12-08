"""Exact finite-law reference for positive-flow two-step harmonic gradients.

No neural modules, random sampling, optimizer, TRAIN/DEV/TEST or provider calls.
Fraction forward-mode derivatives and independent outcome/score enumeration
test distinct computations. Infinite roulette is checked by exact recurrences,
never by dropping its tail or simulating a capped law and calling it exact.
"""

import argparse
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


DIM = 5
ZERO = (F(0),) * DIM


def add(left, right):
    return tuple(a + b for a, b in zip(left, right, strict=True))


def scale(value, vector):
    return tuple(value * x for x in vector)


def basis(index, value=F(1)):
    return tuple(F(value) if j == index else F(0) for j in range(DIM))


@dataclass(frozen=True)
class Dual:
    value: F
    grad: tuple = ZERO

    def __add__(self, other):
        other = dual(other)
        return Dual(self.value + other.value, add(self.grad, other.grad))

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, scale(-1, self.grad))

    def __sub__(self, other):
        return self + -dual(other)

    def __rsub__(self, other):
        return dual(other) + -self

    def __mul__(self, other):
        other = dual(other)
        return Dual(self.value * other.value,
                    add(scale(other.value, self.grad), scale(self.value, other.grad)))

    __rmul__ = __mul__

    def inverse(self):
        return Dual(1 / self.value, scale(-1 / self.value ** 2, self.grad))

    def __truediv__(self, other):
        return self * dual(other).inverse()

    def __rtruediv__(self, other):
        return dual(other) * self.inverse()

    def __pow__(self, exponent):
        if type(exponent) is not int or exponent < 0:
            raise ValueError("Only nonnegative integer powers")
        result = dual(1)
        for _ in range(exponent):
            result = result * self
        return result


def dual(value):
    return value if isinstance(value, Dual) else Dual(F(value))


def product(values):
    result = F(1)
    for value in values:
        result *= value
    return result


PREFIX = Dual(F(2, 5), basis(0, F(1, 7)))
NODES = (
    {"p": Dual(F(1, 3), add(basis(1, F(1, 8)), basis(3, F(1, 70)))),
     "x": (Dual(F(3, 5), add(basis(3, F(1, 20)), basis(4, F(1, 35)))),
           Dual(F(9, 10), add(basis(3, -F(1, 25)), basis(4, F(1, 45)))))},
    {"p": Dual(F(3, 4), add(basis(2, -F(1, 9)), basis(3, -F(1, 80)))),
     "x": (Dual(F(2, 3), add(basis(3, F(1, 30)), basis(4, -F(1, 50)))),
           Dual(F(5, 6), add(basis(3, F(1, 40)), basis(4, F(1, 60)))))},
)


def conditional_q(node):
    return (1 - node["p"]) * node["x"][0] + node["p"] * node["x"][1]


def conditional_c(q, horizon=None):
    if horizon is None:
        return 2 * q / (1 + q)
    return 1 - sum(((1 - q) / 2) ** n for n in range(1, horizon + 1))


def forward(horizon=None, outer_k=None):
    values = [conditional_c(conditional_q(node), horizon) for node in NODES]
    q0 = PREFIX * values[0] + (1 - PREFIX) * values[1]
    root = F(1, 2) + F(1, 2) / q0 if outer_k is None else (
        F(1, 2) + F(1, 2) * sum((1 - q0) ** n for n in range(outer_k + 2)))
    return q0, root


def polynomial(values, coefficients):
    """Leave-one-out products allow X=1; never divide by 1-X."""
    value = 1 - sum(c * product(1 - x for x in values[:n])
                    for n, c in enumerate(coefficients, 1))
    weights = [sum(coefficients[n - 1] * product(1 - values[k] for k in range(n) if k != j)
                   for n in range(j + 1, len(values) + 1)) for j in range(len(values))]
    return value, weights


def enumerate_estimator(horizon, mode):
    moments = {name: ZERO for name in ("gradient", "full_leaf_lr", "wrong_prefix_weight", "no_prefix", "detached_prefix")}
    mean, second, expected_leaves, trajectories = F(0), F(0), F(0), 0
    prefix_gradient = ZERO
    for state, node in enumerate(NODES):
        prefix_probability = PREFIX if state == 0 else 1 - PREFIX
        prefix_score = scale(1 / prefix_probability.value, prefix_probability.grad)
        if mode == "cap":
            lengths = [(n, F(1, 2 ** n) if n < horizon else F(1, 2 ** (horizon - 1))) for n in range(1, horizon + 1)]
        else:
            lengths = [(horizon, F(1))]
        for count, length_probability in lengths:
            coefficients = ([F(1, 2 ** n) for n in range(1, count + 1)]
                            if mode == "deterministic" else [F(1, 2)] * count)
            for outcomes in itertools.product((0, 1), repeat=count):
                leaf_probabilities = [node["p"] if outcome else 1 - node["p"] for outcome in outcomes]
                probability = prefix_probability.value * length_probability * product(p.value for p in leaf_probabilities)
                xs = [node["x"][outcome] for outcome in outcomes]
                value, weights = polynomial([x.value for x in xs], coefficients)
                path, leaf_lr, full_lr = ZERO, ZERO, ZERO
                for weight, x, p in zip(weights, xs, leaf_probabilities, strict=True):
                    score = scale(1 / p.value, p.grad)
                    path = add(path, scale(weight, x.grad))
                    leaf_lr = add(leaf_lr, scale(weight * x.value, score))
                    full_lr = add(full_lr, scale(value, score))
                prefix_term = scale(value, prefix_score)
                correct = add(add(path, leaf_lr), prefix_term)
                wrong = add(add(path, leaf_lr), scale(sum(w * x.value for w, x in zip(weights, xs, strict=True)), prefix_score))
                no_prefix = add(path, leaf_lr)
                detached = tuple(v if k != 3 else F(0) for k, v in enumerate(correct))
                for name, vector in (("gradient", correct), ("full_leaf_lr", add(add(path, full_lr), prefix_term)),
                                     ("wrong_prefix_weight", wrong), ("no_prefix", no_prefix), ("detached_prefix", detached)):
                    moments[name] = add(moments[name], scale(probability, vector))
                prefix_gradient = add(prefix_gradient, scale(probability, prefix_term))
                mean += probability * value
                second += probability * value ** 2
                expected_leaves += probability * count
                trajectories += 1
                assert F(1, 2) <= value <= 1 and all(w >= 0 for w in weights)
                assert sum(weights) <= 2
    return {**moments, "mean": mean, "variance": second - mean ** 2,
            "expected_leaves": expected_leaves, "trajectories": trajectories,
            "prefix_gradient": prefix_gradient}


def check_roulette_recursion():
    rows = []
    for node in NODES:
        p = node["p"].value
        q = conditional_q(node).value
        alpha = 1 - q
        gamma = (1 - p) * (1 - node["x"][0].value) ** 2 + p * (1 - node["x"][1].value) ** 2
        mt = alpha / (1 - alpha / 2)
        st = gamma * (1 + mt) / (1 - gamma / 2)
        assert mt == alpha * (1 + mt / 2)
        assert st == gamma * (1 + mt + st / 2)
        assert 1 - mt / 2 == conditional_c(q)
        expected_weight_sum = F(1, 2) / (1 - alpha / 2) ** 2
        assert expected_weight_sum == 2 / (1 + q) ** 2
        rows.append({"q": q, "E_Chat": 1 - mt / 2, "Var_Chat": (st - mt ** 2) / 4,
                     "expected_weight_sum": expected_weight_sum, "expected_leaves": F(2)})
    return rows


def derivative_tail(q, horizon):
    t = (1 - q) / 2
    exact = 2 / (1 + q) ** 2
    approximate = sum(F(n, 2) * t ** (n - 1) for n in range(1, horizon + 1))
    tail = t ** horizon * ((horizon + 1) - horizon * t)
    assert 1 - approximate / exact == tail
    return tail


def encode(value):
    if isinstance(value, F):
        return {"exact": str(value), "float": float(value)}
    if isinstance(value, Dual):
        return {"value": encode(value.value), "gradient": encode(value.grad)}
    if isinstance(value, dict):
        return {str(key): encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def run():
    exact_q, exact_u = forward()
    rows = []
    for horizon in range(1, 8):
        q, u = forward(horizon)
        deterministic = enumerate_estimator(horizon, "deterministic")
        cap = enumerate_estimator(horizon, "cap")
        for result in (deterministic, cap):
            assert result["mean"] == q.value
            assert result["gradient"] == result["full_leaf_lr"] == q.grad
            # J=1 is affine: the omitted constant is a legal root baseline.
            # The incorrect replacement becomes biased at nonlinear J>=2.
            assert (result["wrong_prefix_weight"] == q.grad) == (horizon == 1)
            assert result["no_prefix"] != q.grad
            assert result["detached_prefix"] != q.grad
            assert result["gradient"][3] != 0
        assert deterministic["variance"] <= cap["variance"]
        assert cap["expected_leaves"] == 2 * (1 - F(1, 2 ** horizon))
        assert deterministic["expected_leaves"] == horizon
        assert exact_q.value <= q.value and u.value <= exact_u.value
        rows.append({"J": horizon, "q0_J": q, "U0_J": u, "deterministic": deterministic, "cap": cap})
    wrong = enumerate_estimator(3, "wrong_fixed_N")
    assert wrong["mean"] != forward(3)[0].value
    assert polynomial([F(1), F(1, 2)], [F(1, 2), F(1, 2)]) == (F(1), [F(3, 4), F(0)])
    for horizon in (1, 2, 3, 7, 12):
        for q in [F(1, 2), F(3, 5), F(3, 4), F(1)]:
            t = (1 - q) / 2
            bias = conditional_c(q, horizon) - conditional_c(q)
            assert bias == t ** (horizon + 1) / (1 - t)
            assert 0 <= bias <= F(1, 3 * 4 ** horizon)
            assert derivative_tail(q, horizon) <= F(3 * horizon + 4, 4 ** (horizon + 1))
    j, k = 12, 12
    qj, uj = forward(j)
    _, primitive = forward(j, k)
    coefficient = sum(F(n + 1) * (1 - qj.value) ** n for n in range(k + 1))
    multiplier_gradient = scale(-coefficient / 2, qj.grad)
    assert multiplier_gradient == primitive.grad
    outer_relative_tail = 1 - coefficient * qj.value ** 2
    assert 0 <= outer_relative_tail <= F(29, 3 ** 14)
    assert 0 <= exact_u.value - uj.value <= F(3, 8 * 4 ** j)
    assert 0 <= uj.value - primitive.value <= F(1, 4 * 3 ** 13)
    # Equal terminal marginal laws, different information timing, positive flows.
    revealed, delayed = F(11, 10), F(13, 12)
    assert revealed - delayed == F(1, 60)
    # Reusing a random prefix between D and A biases despite distinct leaf RNGs.
    cs, ds, outer_a = [F(2, 3), F(1)], [F(4, 3), F(-2)], [F(5, 3), F(1)]
    independent = -F(1, 2) * sum(outer_a) / 2 * sum(ds) / 2
    shared = -F(1, 2) * sum(a * d for a, d in zip(outer_a, ds, strict=True)) / 2
    assert independent == F(2, 9) and shared == -F(1, 18)
    # True gradient cancels; finite-J scalar tail bounds imply no relative full-gradient bound.
    qa, qb, weight, dweight, dqa = F(3, 4), F(7, 8), F(1, 2), F(30, 7), F(1)
    exact_cancel = dweight * (conditional_c(qa) - conditional_c(qb)) + weight * 2 / (1 + qa) ** 2 * dqa
    ja = sum(F(n, 2) * ((1 - qa) / 2) ** (n - 1) for n in range(1, j + 1))
    approximate_cancel = dweight * (conditional_c(qa, j) - conditional_c(qb, j)) + weight * ja * dqa
    assert exact_cancel == 0 and approximate_cancel != 0
    # Numeric surrogate values contain log(1/2), even when its derivative is zero.
    # Differentiating weights adds an erroneous coefficient times log(2).
    constant_leaf = Dual(F(3, 4), basis(4))
    constant_value, constant_weights = polynomial([constant_leaf, constant_leaf], [F(1, 2), F(1, 4)])
    spurious_log2 = -sum(w.grad[4] * constant_leaf.value for w in constant_weights)
    assert constant_value.grad[4] == F(5, 8) and spurious_log2 == F(3, 8)
    return {"status": "passed", "scope": "exact finite-law mathematics only", "random_draws": 0,
            "neural_calls": 0, "optimizer_updates": 0, "formal_TRAIN_DEV_TEST": False,
            "parameter_coordinates": ["prefix_probability", "leaf_probability_A", "leaf_probability_B", "shared_prefix_transport_into_leaf_law_and_payoff", "leaf_direct_path"],
            "exact_q0": exact_q, "exact_U0": exact_u, "finite_enumerations": rows,
            "exact_unbounded_roulette_moment_recurrences": check_roulette_recursion(),
            "wrong_fixed_N3_mean": wrong["mean"], "correct_J3_mean": forward(3)[0].value,
            "J12_K12": {"q0_J": qj, "U0_J": uj, "root_primitive": primitive,
                         "expected_A12": coefficient, "outer_relative_coefficient_tail": outer_relative_tail,
                         "outer_tail_uniform_bound": F(29, 3 ** 14), "inner_value_bound": F(1, 3 * 4 ** 12),
                         "inner_relative_derivative_tail_bound": F(40, 4 ** 13)},
            "information_timing": {"revealed": revealed, "delayed": delayed, "gap": revealed - delayed},
            "shared_prefix_normalizer_counterexample": {"independent_K1_gradient": independent, "shared_prefix_K1_gradient": shared},
            "no_weight_stopgrad_counterexample": {"correct_gradient": constant_value.grad[4], "spurious_log2_coefficient": spurious_log2},
            "no_relative_full_gradient_bound": {"exact_q0_directional_gradient": exact_cancel, "J12_q0_directional_gradient": approximate_cancel}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = encode(run())
    result["reference_source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    path = Path(args.output)
    with path.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "source_sha256": result["reference_source_sha256"],
                      "result_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "finite_J_profiles": 7, "random_draws": 0, "neural_calls": 0}))


if __name__ == "__main__":
    main()
