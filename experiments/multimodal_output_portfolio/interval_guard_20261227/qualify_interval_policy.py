"""Exact-rational controls and a frozen unsigned boundary workload."""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random

from interval_policy import (U64_MAX, backward_values, choose, exhaustive_moment,
                             occupancy_difference, upper_advantage)


def weights(rng, count):
    raw = [rng.randrange(1, 13) for _ in range(count)]
    return [F(value, sum(raw)) for value in raw]


def enclosure(value, scale):
    scaled = value * scale
    return scaled.numerator // scaled.denominator, -(-scaled.numerator // scaled.denominator)


def main():
    root, rng = Path(__file__).parent, random.Random(2026122708)
    box_count, kernel_count, strict_count = 500, 48, 0
    for _ in range(box_count):
        old, proposed = weights(rng, 4), weights(rng, 4)
        bounds = []
        for action in range(4):
            lower = F(rng.randrange(20), 7)
            bounds.append((lower, lower + F(rng.randrange(20), 11)))
        corners = [sum((after - before) * q for before, after, q in zip(old, proposed, point))
                   for point in itertools.product(*bounds)]
        assert upper_advantage(old, proposed, bounds) == max(corners)
    for case in range(kernel_count):
        horizon, states, actions = 1 + case % 3, 2, 3
        kernels = [[[[p * F(rng.randrange(1, 13), 8) for p in weights(rng, states)]
                     for action in range(actions)] for state in range(states)] for time in range(horizon)]
        old = [[weights(rng, actions) for state in range(states)] for time in range(horizon)]
        terminal, initial = [F(rng.randrange(1, 20), 9) for _ in range(states)], weights(rng, states)
        old_values, old_q = backward_values(kernels, old, terminal)
        proposed = [[None] * states for _ in range(horizon)]
        for time in range(horizon):
            for state in range(states):
                q = old_q[time][state]
                candidate = [F(int(action == min(range(actions), key=q.__getitem__))) for action in range(actions)]
                bounds = [(F(lo, 1024), F(hi, 1024)) for lo, hi in (enclosure(value, 1024) for value in q)]
                proposed[time][state] = candidate if upper_advantage(old[time][state], candidate, bounds) <= 0 else old[time][state]
        new_values, _ = backward_values(kernels, proposed, terminal)
        difference, terms = occupancy_difference(kernels, old, proposed, terminal, initial)
        assert difference == sum(terms) and difference <= 0 and all(term <= 0 for term in terms)
        assert all(after <= before for before_layer, after_layer in zip(old_values, new_values)
                   for before, after in zip(before_layer, after_layer))
        exact_old = exhaustive_moment(kernels, old, terminal, initial)
        exact_new = exhaustive_moment(kernels, proposed, terminal, initial)
        assert exact_old == sum(p * value for p, value in zip(initial, old_values[0]))
        assert exact_new - exact_old == difference
        strict_count += difference < 0

    # A lower center does not imply a smaller true exponential moment.
    old, proposed, bounds = [F(1), F(0)], [F(0), F(1)], [(F(9), F(11)), (F(6), F(12))]
    assert sum(bounds[1]) < sum(bounds[0])
    assert upper_advantage(old, proposed, bounds) == 3
    assert sum((p - o) * q for o, p, q in zip(old, proposed, [F(9), F(12)])) == 3

    cases = []
    edges = [0, 1, 2, (1 << 53) - 1, 1 << 53, (1 << 63) - 1, 1 << 63, U64_MAX - 1, U64_MAX]
    for a, b, c in itertools.product(edges[:4] + edges[-2:], repeat=3):
        bounds = [(a, a), (b, b), (c, c)]
        cases.append({"function": "choose", "arguments": [v for pair in bounds for v in pair],
                      "expected": {"status": "returned", "values": [choose(bounds)]}})
    for _ in range(140):
        bounds = [tuple(sorted((rng.randrange(1 << 64), rng.randrange(1 << 64)))) for _ in range(3)]
        action = choose(bounds)
        if action:
            assert bounds[action][1] < bounds[0][0]
        cases.append({"function": "choose", "arguments": [v for pair in bounds for v in pair],
                      "expected": {"status": "returned", "values": [action]}})
    for threshold in (1 << 53, (1 << 63) - 1, 1 << 63):
        for a, b, c in ((threshold, threshold - 1, threshold + 1),
                        (threshold + 1, threshold, threshold),
                        (threshold - 1, threshold, threshold + 1)):
            bounds = [(a, a), (b, b), (c, c)]
            cases.append({"function": "choose", "arguments": [v for pair in bounds for v in pair],
                          "expected": {"status": "returned", "values": [choose(bounds)]}})
    for invalid in ([1, 0, 0, 0, 0, 0], [0, 0, U64_MAX, 0, 0, 0], [0, 0, 0, 0, U64_MAX, 0]):
        try:
            choose(list(zip(invalid[::2], invalid[1::2])))
        except ValueError:
            pass
        else:
            raise AssertionError("Reversed interval was accepted")
        cases.append({"function": "choose", "arguments": invalid, "expected": {"status": "trapped"}})
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "repetitions": 1, "warmup_iterations": 0}
    assert len(cases) <= 512
    (root / "workload.json").write_text(json.dumps(workload, separators=(",", ":")) + "\n")
    workload_sha = hashlib.sha256((root / "workload.json").read_bytes()).hexdigest()
    assert workload_sha == "44cab5d975ecfc77db29afa9ba948acd11029155b2ee0d86857645259737a82e"
    # Added after workload construction; no RNG use or native-case reordering.
    variable_kernels = [
        [[[F(1, 2), F(1, 2)]], [[F(1, 3), F(2, 3)], [F(1), F(0)]]],
        [[[F(1), F(0)]], [[F(0), F(1)], [F(1, 4), F(3, 4)], [F(1, 2), F(1, 2)]]]]
    variable_policy = [[[F(1)], [F(1, 4), F(3, 4)]], [[F(1)], [F(1, 2), F(1, 3), F(1, 6)]]]
    variable_terminal, variable_initial = [F(3, 7), F(11, 7)], [F(2, 5), F(3, 5)]
    variable_values, _ = backward_values(variable_kernels, variable_policy, variable_terminal)
    variable_exact = exhaustive_moment(variable_kernels, variable_policy, variable_terminal, variable_initial)
    assert variable_exact == F(5, 7)
    assert variable_exact == sum(p * v for p, v in zip(variable_initial, variable_values[0]))
    wrong_type_cases = 0
    for bad in (0.0, float("nan"), float("inf"), True, "0"):
        calls = [lambda: choose([(0, 1), (bad, 1), (0, 1)]),
                 lambda: upper_advantage([bad, F(1)], [F(0), F(1)], [(F(0), F(1))] * 2),
                 lambda: upper_advantage([F(1), F(0)], [F(0), F(1)], [(bad, F(1)), (F(0), F(1))]),
                 lambda: backward_values([[[[bad]]]], [[[F(1)]]], [F(1)]),
                 lambda: backward_values([[[[F(1)]]]], [[[bad]]], [F(1)]),
                 lambda: backward_values([[[[F(1)]]]], [[[F(1)]]], [bad]),
                 lambda: occupancy_difference([[[[F(1)]]]], [[[F(1)]]], [[[F(1)]]], [F(1)], [bad]),
                 lambda: exhaustive_moment([[[[F(1)]]]], [[[F(1)]]], [F(1)], [bad]),
                 lambda: exhaustive_moment([[[[bad]]]], [[[F(1)]]], [F(1)], [F(1)])]
        for call in calls:
            try:
                call()
            except TypeError:
                wrong_type_cases += 1
            else:
                raise AssertionError("Nonexact/boolean scalar entered the exact certificate API")
    report = {"schema": "hepta.ndu.interval-policy.qualification.v1", "passed": True,
              "box_corner_exact_cases": box_count, "exact_positive_kernel_models": kernel_count,
              "strictly_improved_models": strict_count, "center_only_counterexample_retained": True,
              "integer_boundary_cases": len(cases), "native_executed": False,
              "nonuniform_action_path_check": {"passed": True, "exact_moment": "5/7"},
              "wrong_scalar_type_cases_rejected": wrong_type_cases,
              "native_workload_bytes_unchanged": True,
              "arithmetic": "Python exact integers/Fraction; no empirical model or benchmark data read",
              "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                                for name in ("interval_policy.py", "qualify_interval_policy.py", "choose_interval.hia", "workload.json")}}
    (root / "QUALIFICATION.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
