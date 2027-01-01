"""Exact finite checks of the stated posterior migration identities and bounds."""

import argparse
import hashlib
import itertools
import json
import platform
import time
from fractions import Fraction as F
from pathlib import Path


def matrix(rows):
    return tuple(tuple(F(value) for value in row) for row in rows)


def identity(size):
    return matrix([[int(i == j) for j in range(size)] for i in range(size)])


def mm(left, right):
    assert len(left[0]) == len(right)
    return tuple(
        tuple(sum(a * b for a, b in zip(row, column)) for column in zip(*right))
        for row in left
    )


def mv(operator, vector):
    assert len(operator[0]) == len(vector)
    return tuple(sum(a * b for a, b in zip(row, vector)) for row in operator)


def add(left, right, factor=F(1)):
    return tuple(
        tuple(a + factor * b for a, b in zip(row, other))
        for row, other in zip(left, right)
    )


def diagonal(values):
    return matrix(
        [
            [value if i == j else 0 for j in range(len(values))]
            for i, value in enumerate(values)
        ]
    )


def op_norm(operator):
    return max(sum(abs(value) for value in column) for column in zip(*operator))


def distance(left, right):
    return sum(abs(a - b) for a, b in zip(left, right))


def generator(operator):
    size = len(operator)
    return (
        all(len(row) == size for row in operator)
        and all(sum(column) == 0 for column in zip(*operator))
        and all(operator[i][j] >= 0 for i in range(size) for j in range(size) if i != j)
    )


def stochastic(operator):
    return all(value >= 0 for row in operator for value in row) and all(
        sum(column) == 1 for column in zip(*operator)
    )


def advance(operator, vector, steps):
    for _ in range(steps):
        vector = mv(operator, vector)
    return vector


def observe(likelihood, vector):
    raw = mv(likelihood, vector)
    total = sum(raw)
    if total <= 0:
        raise ValueError("positive observation mass is required")
    return tuple(value / total for value in raw), total


def encoded(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: encoded(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded(item) for item in value]
    return value


def run():
    q = matrix([[-2, 1], [2, -1]])
    lift = matrix([[F(1, 2), 0], [F(1, 2), 0], [0, F(1, 3)], [0, F(2, 3)]])
    aggregate = matrix([[1, 1, 0, 0], [0, 0, 1, 1]])
    internal = matrix([[-3, 3, 0, 0], [3, -3, 0, 0], [0, 0, -4, 2], [0, 0, 4, -2]])
    child_q = add(mm(mm(lift, q), aggregate), internal)
    old_d = (diagonal((F(3, 4), F(1, 4))), diagonal((F(1, 4), F(3, 4))))
    child_d = (
        diagonal((F(3, 4), F(3, 4), F(1, 4), F(1, 4))),
        diagonal((F(1, 4), F(1, 4), F(3, 4), F(3, 4))),
    )
    rate = F(6)
    old_p = add(identity(2), q, 1 / rate)
    child_p = add(identity(4), child_q, 1 / rate)
    assert generator(q) and generator(child_q)
    assert stochastic(lift) and stochastic(aggregate)
    assert stochastic(old_p) and stochastic(child_p)
    assert mm(aggregate, lift) == identity(2)
    assert mm(child_q, lift) == mm(lift, q)
    assert mm(child_p, lift) == mm(lift, old_p)
    assert all(mm(new, lift) == mm(lift, old) for new, old in zip(child_d, old_d))
    initial = (F(2, 5), F(3, 5))
    old_f, child_f = (F(2), F(-1)), (F(2), F(2), F(-1), F(-1))
    frontier = [((), initial, mv(lift, initial))]
    exact_count = 0
    digest = hashlib.sha256()
    for _ in range(4):
        following = []
        for history, old, new in frontier:
            for steps, symbol in itertools.product((0, 1, 3), (0, 1)):
                old_next, old_mass = observe(old_d[symbol], advance(old_p, old, steps))
                new_next, new_mass = observe(
                    child_d[symbol], advance(child_p, new, steps)
                )
                assert new_next == mv(lift, old_next)
                assert old_mass == new_mass
                assert sum(a * b for a, b in zip(old_f, old_next)) == sum(
                    a * b for a, b in zip(child_f, new_next)
                )
                path = history + ((steps, symbol),)
                digest.update(
                    json.dumps(encoded((path, old_next, new_next, old_mass))).encode()
                )
                following.append((path, old_next, new_next))
                exact_count += 1
        frontier = following

    exact_full_depth_histories = len(frontier)

    perturbed_q = add(
        child_q,
        matrix([[-F(1, 10), 0, 0, 0], [F(1, 10), 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]),
    )
    perturbed_p = add(identity(4), perturbed_q, 1 / rate)
    perturbed_zero = diagonal((F(19, 25), F(37, 50), F(1, 4), F(1, 4)))
    perturbed_d = (perturbed_zero, add(identity(4), perturbed_zero, F(-1)))
    assert generator(perturbed_q) and stochastic(perturbed_p)
    eta = op_norm(add(mm(perturbed_q, lift), mm(lift, q), F(-1)))
    beta = min(
        value
        for operator in old_d + perturbed_d
        for i, row in enumerate(operator)
        for j, value in enumerate(row)
        if i == j
    )
    assert beta > 0
    frontier = [(initial, mv(lift, initial), F(0))]
    approximate_count = 0
    maximum_error = F(0)
    maximum_recursive_bound = F(0)
    for _ in range(3):
        following = []
        for old, new, budget in frontier:
            previous_actual = distance(new, mv(lift, old))
            assert previous_actual <= budget
            for steps, symbol in itertools.product((0, 1, 3), (0, 1)):
                old_pre = advance(old_p, old, steps)
                new_pre = advance(perturbed_p, new, steps)
                pre_error = distance(new_pre, mv(lift, old_pre))
                assert pre_error <= previous_actual + F(steps) * eta / rate
                old_next, old_mass = observe(old_d[symbol], old_pre)
                new_next, new_mass = observe(perturbed_d[symbol], new_pre)
                assert old_mass >= beta and new_mass >= beta
                kappa = op_norm(
                    add(mm(perturbed_d[symbol], lift), mm(lift, old_d[symbol]), F(-1))
                )
                size = op_norm(perturbed_d[symbol])
                actual = distance(new_next, mv(lift, old_next))
                local_bound = min(F(2), 2 * (size * pre_error + kappa) / beta)
                next_budget = min(
                    F(2), 2 * (size * (budget + F(steps) * eta / rate) + kappa) / beta
                )
                assert actual <= local_bound <= next_budget
                maximum_error = max(maximum_error, actual)
                maximum_recursive_bound = max(maximum_recursive_bound, next_budget)
                following.append((old_next, new_next, next_budget))
                approximate_count += 1
        frontier = following

    prior = (F(1, 2), F(1, 2))
    first, _ = observe(diagonal((F(4, 5), F(1, 5))), prior)
    second, _ = observe(diagonal((F(1, 5), F(4, 5))), prior)
    coarse_first, _ = observe(diagonal((F(1, 2),)), (F(1),))
    coarse_second, _ = observe(diagonal((F(1, 2),)), (F(1),))
    assert coarse_first == coarse_second and first != second
    normalization = []
    for epsilon in (F(1, 10), F(1, 100), F(1, 10000)):
        left, right = (epsilon, F(0)), (F(0), epsilon)
        normalized_left, _ = observe(identity(2), left)
        normalized_right, _ = observe(identity(2), right)
        assert distance(normalized_left, normalized_right) == 2
        normalization.append(
            {
                "epsilon": epsilon,
                "raw_distance": distance(left, right),
                "normalized_distance": F(2),
            }
        )
    rejected_zero = False
    try:
        observe(diagonal((0, 0)), prior)
    except ValueError:
        rejected_zero = True
    assert rejected_zero

    weak_q = matrix([[-1, 0], [1, 0]])
    weak_child_q = matrix([[-1, 0, 0], [1, -2, 0], [0, 2, 0]])
    weak_r = matrix([[F(1, 2), 0], [F(1, 2), 0], [0, 1]])
    weak_a = matrix([[1, 1, 0], [0, 0, 1]])
    assert generator(weak_q) and generator(weak_child_q)
    assert stochastic(weak_r) and stochastic(weak_a)
    assert mm(weak_a, weak_r) == identity(2)
    assert mm(weak_child_q, weak_r) == mm(weak_r, weak_q)
    assert mm(weak_a, weak_child_q) != mm(weak_q, weak_a)

    mass_floor, difference = F(1, 4), F(1, 8)
    sharp_r = (
        mass_floor / (mass_floor + difference),
        difference / (mass_floor + difference),
    )
    sharp_new, sharp_new_mass = observe(diagonal((mass_floor + difference, 0)), sharp_r)
    sharp_old, sharp_old_mass = observe(diagonal((mass_floor + difference,)), (F(1),))
    sharp_actual = distance(sharp_new, sharp_r)
    assert sharp_old == (F(1),)
    assert sharp_new_mass == mass_floor and sharp_old_mass == mass_floor + difference
    assert sharp_actual == F(2, 3) and sharp_actual > difference / mass_floor
    assert sharp_actual <= 2 * difference / mass_floor

    rare_likelihood = diagonal((1, 1, 0))
    rare_epsilon = F(1, 10000)
    rare_old = (rare_epsilon, F(0), 1 - rare_epsilon)
    rare_new = (F(0), rare_epsilon, 1 - rare_epsilon)
    rare_old_after, rare_old_mass = observe(rare_likelihood, rare_old)
    rare_new_after, rare_new_mass = observe(rare_likelihood, rare_new)
    assert rare_old_mass == rare_new_mass == rare_epsilon
    assert distance(rare_old_after, rare_new_after) == 2
    return {
        "schema": "hepta.phase-posterior-migration.finite-check.v1",
        "all_checks_passed": True,
        "arithmetic": "fractions.Fraction; no floating comparison",
        "model": {
            "Q": q,
            "child_Q": child_q,
            "R": lift,
            "A": aggregate,
            "uniformization_rate": rate,
        },
        "exact_filter_prefixes_checked": exact_count,
        "exact_max_history_events": 4,
        "exact_full_depth_histories": exact_full_depth_histories,
        "exact_path_outputs_sha256": digest.hexdigest(),
        "approximate_filter_prefixes_checked": approximate_count,
        "approximate_max_history_events": 3,
        "generator_residual_eta": eta,
        "evidence_lower_bound_beta": beta,
        "maximum_actual_posterior_l1_error": maximum_error,
        "maximum_recursive_upper_bound": maximum_recursive_bound,
        "information_loss_counterexample": {
            "same_old_state": coarse_first,
            "same_clock": 1,
            "same_history_length": 1,
            "new_state_y0": first,
            "new_state_y1": second,
        },
        "normalization_counterexamples": normalization,
        "image_not_strong_aggregation": {
            "A_child_Q": mm(weak_a, weak_child_q),
            "Q_A": mm(weak_q, weak_a),
        },
        "factor_two_counterexample": {
            "beta": mass_floor,
            "kappa": difference,
            "actual_error": sharp_actual,
            "incorrect_without_two": difference / mass_floor,
        },
        "rare_evidence_probability_example": {
            "epsilon": rare_epsilon,
            "prior_distance": distance(rare_old, rare_new),
            "posterior_distance": distance(rare_old_after, rare_new_after),
        },
        "zero_evidence_rejected": rejected_zero,
        "native_calls": 0,
        "owner_calls": 0,
        "independent_task_episodes": 0,
        "scope": "Finite exact algebra and discrete uniformization checks; continuous-time result is proved separately, with no physical-runtime or RSI gain claim.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    start = time.monotonic()
    result = run()
    result.update(
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(),
        elapsed_seconds=time.monotonic() - start,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(encoded(result), ensure_ascii=False, indent=2) + "\n"
    )
    print(
        json.dumps(
            encoded(
                {
                    key: result[key]
                    for key in (
                        "all_checks_passed",
                        "exact_filter_prefixes_checked",
                        "approximate_filter_prefixes_checked",
                        "generator_residual_eta",
                        "evidence_lower_bound_beta",
                        "maximum_actual_posterior_l1_error",
                        "maximum_recursive_upper_bound",
                        "source_sha256",
                        "elapsed_seconds",
                    )
                }
            )
        )
    )


if __name__ == "__main__":
    main()
