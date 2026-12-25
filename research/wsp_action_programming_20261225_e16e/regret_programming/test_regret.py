from fractions import Fraction
import itertools
import unittest

import numpy as np

from constraints import occupancy, upward


class RegretBoundTests(unittest.TestCase):
    def setUp(self):
        self.edges = [[None] * 6 for _ in range(4)]
        self.edges[0][1] = [(Fraction(1, 2), 1, Fraction()), (Fraction(1, 2), 2, Fraction())]
        self.edges[0][2] = [(Fraction(3, 4), 1, Fraction()), (Fraction(1, 4), 3, Fraction())]
        self.edges[0][3] = [(Fraction(1), 3, Fraction())]
        self.edges[1][1] = [(Fraction(1), 3, Fraction())]
        self.edges[2][2] = [(Fraction(1), 3, Fraction())]
        self.legal = [(0, 1, 2, 3, 4, 5), (0, 1, 4, 5), (0, 2, 4, 5), (0, 4, 5)]
        self.rewards = [[Fraction((position + 1) * (action - 2), 13) for action in range(6)] for position in range(4)]

    def values(self, policy=None):
        values = [Fraction()] * 4
        optimal_actions = [0] * 4
        alternatives = [[None] * 6 for _ in range(4)]
        for position in reversed(range(4)):
            for action in self.legal[position]:
                alternatives[position][action] = self.rewards[position][action]
                if self.edges[position][action] is not None:
                    alternatives[position][action] += sum((probability * values[child] for probability, child, _ in self.edges[position][action]), Fraction())
            optimal_actions[position] = max(self.legal[position], key=lambda action: (alternatives[position][action], -action))
            selected = optimal_actions[position] if policy is None else policy[position]
            values[position] = alternatives[position][selected]
        return values, optimal_actions, alternatives

    def test_exhaustive_bellman_identity_and_upper_bound(self):
        optimal_values, teacher, alternatives = self.values()
        _, upper = occupancy(self.edges, teacher)
        checked = 0
        for policy in itertools.product(*self.legal):
            policy_values, _, _ = self.values(policy)
            visits, proposed_upper = occupancy(self.edges, policy)
            self.assertEqual(proposed_upper, upper)
            self.assertTrue(all(visit <= bound for visit, bound in zip(visits, upper, strict=True)))
            expected_regret = sum((visits[position] * (optimal_values[position] - alternatives[position][action]) for position, action in enumerate(policy)), Fraction())
            self.assertEqual(optimal_values[0] - policy_values[0], expected_regret)
            surrogate = sum((upper[position] * (optimal_values[position] - alternatives[position][action]) for position, action in enumerate(policy)), Fraction())
            self.assertLessEqual(expected_regret, surrogate)
            checked += 1
        self.assertEqual(checked, 288)
        self.assertEqual(upper[3], Fraction(1))

    def test_hinge_including_fixed_scores_and_ties(self):
        margin = Fraction(1, 64)
        optimal_values, teacher, alternatives = self.values()
        for score_row in itertools.product((Fraction(-1), Fraction(), Fraction(1)), repeat=6):
            selected = max(self.legal[0], key=lambda action: (score_row[action], -action))
            exact_regret = optimal_values[0] - alternatives[0][selected]
            bound = sum(((optimal_values[0] - alternatives[0][action]) * max(margin - score_row[teacher[0]] + score_row[action], Fraction()) ** 2 / margin ** 2 for action in self.legal[0] if action != teacher[0]), Fraction())
            self.assertLessEqual(exact_regret, bound)

    def test_upward_rounding_signed_and_underflow(self):
        for original in (Fraction(1, 3), Fraction(-1, 3), Fraction(1, 1 << 1080), Fraction(-1, 1 << 1080), Fraction()):
            rounded = upward(original)
            self.assertGreaterEqual(Fraction(rounded), original)
            self.assertLess(Fraction(float(np.nextafter(rounded, -np.inf))), original)


if __name__ == "__main__":
    unittest.main()
