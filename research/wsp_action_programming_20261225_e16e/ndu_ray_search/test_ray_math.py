from fractions import Fraction
from itertools import product
from types import SimpleNamespace
import unittest

import numpy as np

from ray_math import action_at, action_events, policy_distribution, replace_distribution, pooled
from search import sweep
from collections import Counter


class EnvelopeTests(unittest.TestCase):
    def test_three_way_tie_keeps_removed_middle_action(self):
        lines = [(Fraction(-1), Fraction(1), 3), (Fraction(0), Fraction(1, 2), 0), (Fraction(1), Fraction(0), 2)]
        self.assertEqual(action_events(lines), (3, [(Fraction(1, 2), 0, 2)]))

    def test_endpoint_ties_and_duplicate_slopes(self):
        lines = [(Fraction(0), Fraction(0), 0), (Fraction(1), Fraction(0), 1), (Fraction(1), Fraction(-1), 2)]
        self.assertEqual(action_events(lines), (0, [(Fraction(0), 0, 1)]))
        ending = [(Fraction(0), Fraction(1), 4), (Fraction(1), Fraction(0), 0)]
        self.assertEqual(action_events(ending), (4, [(Fraction(1), 0, 0)]))

    def test_envelope_matches_all_pair_partitions(self):
        lines = [(Fraction(-3), Fraction(1), 2), (Fraction(1), Fraction(-1, 8), 0),
                 (Fraction(2), Fraction(-1, 2), 1), (Fraction(0), Fraction(1, 5), 4)]
        initial, events = action_events(lines)
        actual = initial
        for index, (point, exact, after) in enumerate(events):
            self.assertEqual(action_at(lines, point), exact)
            following = events[index + 1][0] if index + 1 < len(events) else Fraction(1)
            if point < following:
                self.assertEqual(action_at(lines, (point + following) / 2), after)
            actual = after
        self.assertEqual(action_at(lines, Fraction(999, 1000)), actual)

    def test_independent_all_pair_oracle(self):
        coefficients = [(-1, -1), (-1, 0), (0, -1), (0, 0), (0, 1), (1, 0), (1, 1)]
        for selected in product(coefficients, repeat=3):
            lines = [(Fraction(slope), Fraction(intercept), index) for index, (slope, intercept) in enumerate(selected)]
            partitions = {Fraction(0), Fraction(1)}
            for earlier in range(3):
                for later in range(earlier + 1, 3):
                    if lines[earlier][0] != lines[later][0]:
                        crossing = (lines[later][1] - lines[earlier][1]) / (lines[earlier][0] - lines[later][0])
                        if 0 <= crossing <= 1:
                            partitions.add(crossing)
            ordered = sorted(partitions)
            probes = ordered + [(lower + upper) / 2 for lower, upper in zip(ordered[:-1], ordered[1:], strict=True)]
            initial, events = action_events(lines)
            for point in probes:
                actual = initial
                for crossing, exact, after in events:
                    if crossing == point:
                        actual = exact
                        break
                    if crossing < point:
                        actual = after
                scores = [intercept + slope * point for slope, intercept, _ in lines]
                expected = scores.index(max(scores))
                self.assertEqual(actual, expected)


class DistributionTests(unittest.TestCase):
    def test_changes_on_unreachable_branch_do_not_change_root(self):
        case = {"masks": [[True] * 6] * 3, "fees": [Fraction(0), Fraction(1, 10), Fraction(1, 10)],
                "posterior": [Fraction(1, 2), Fraction(3, 4), Fraction(1, 4)],
                "edges": [[None, [(Fraction(1), 1, Fraction(1, 10))], [(Fraction(1), 2, Fraction(1, 10))]], [], []]}
        baseline = policy_distribution(case, bytes([1, 5, 0]))
        changed = policy_distribution(case, bytes([1, 5, 4]))
        self.assertEqual(baseline, changed)
        moved = policy_distribution(case, bytes([2, 5, 4]))
        self.assertEqual(moved["calls"], Fraction(2))
        self.assertEqual(baseline["payoff"], moved["payoff"])
        pool, calls = pooled([baseline, changed])
        replaced = policy_distribution(case, bytes([0, 5, 4]))
        replace_distribution(pool, baseline, replaced, 2)
        expected, _ = pooled([replaced, changed])
        self.assertEqual(pool, expected)
        self.assertEqual(calls, Fraction(2))

    def test_simultaneous_ancestor_opens_changed_branch(self):
        features = np.zeros((4, 53))
        features[0, 0], features[2, 1] = 1, 1
        direction = np.zeros((3, 53))
        direction[1, 0], direction[0, 1] = 1, -1
        masks = [[True, True, True, False, False, False], [True, False, False, False, True, True],
                 [True, True, False, False, False, False], [True, False, False, False, True, True]]
        scores = np.zeros((4, 6))
        scores[0, 1], scores[2, 1], scores[1, 5], scores[3, 4] = 0.5, 0.5, 1, 1
        case = {"features": features, "scores": scores, "masks": masks, "zero_actions": bytes([1, 5, 1, 4]),
                "fees": [Fraction(0), Fraction(1, 10), Fraction(1, 10), Fraction(1, 5)],
                "posterior": [Fraction(1, 2)] * 4,
                "edges": [[None, [(Fraction(1), 1, Fraction(1, 10))], [(Fraction(1), 2, Fraction(1, 10))]],
                          [], [None, [(Fraction(1), 3, Fraction(1, 10))]], []]}
        observed = []
        def metrics(pool, calls, threshold):
            observed.append((dict(pool), calls))
            mean = sum((value * mass for value, mass in pool.items()), Fraction())
            return {"mean": mean, "calls": calls, "pooled_CVaR95": Fraction(), "J": mean}
        baseline = {"mean": Fraction(-1), "calls": Fraction(7), "pooled_CVaR95": Fraction(2), "J": Fraction(-2)}
        sweep([case], direction, {"e6": baseline, "zero159": baseline},
              {"summary": SimpleNamespace(metrics=metrics), "eta": Fraction()}, Counter())
        self.assertEqual(observed[-1], ({Fraction(-1, 10): Fraction(1)}, Fraction(2)))


if __name__ == "__main__":
    unittest.main()
