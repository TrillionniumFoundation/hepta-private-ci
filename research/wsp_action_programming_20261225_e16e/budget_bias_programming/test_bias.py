from fractions import Fraction
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ndu_ray_search"))
from bias_sweep import compile_events, norm_limit
from ray_math import policy_distribution


class BiasProgramTests(unittest.TestCase):
    def test_exact_ball_bound(self):
        radius = Fraction(3, 4)
        for bias_word in (-0.25, -0.0625, 0.0, 0.0625, 0.25):
            parameters = np.zeros((3, 53))
            parameters[:, 48] = bias_word
            parameters[:, 0] = 0.03125
            limit = norm_limit(parameters, radius)
            for numerator in range(9):
                tau = limit * numerator / 8
                exact = [Fraction(float(value)) for value in parameters.ravel()]
                for action in range(3):
                    exact[action * 53 + 48] -= tau
                self.assertLessEqual(sum((value ** 2 for value in exact), Fraction()), radius ** 2)

    def test_call_prefix_and_first_index_tie(self):
        scores = [[Fraction(), Fraction(1, 4), Fraction(-1), Fraction(-1), Fraction(-1), Fraction(-1)],
                  [Fraction(), Fraction(1, 2), Fraction(-1), Fraction(-1), Fraction(-1), Fraction(-1)],
                  [Fraction(), Fraction(-1), Fraction(-1), Fraction(-1), Fraction(-1), Fraction(-1)]]
        previous = Fraction(4)
        for tau in (Fraction(), Fraction(1, 8), Fraction(1, 4), Fraction(3, 8), Fraction(1, 2), Fraction(3, 4)):
            policy = [max(range(6), key=lambda action: (row[action] - (tau if action in (1, 2, 3) else 0), -action)) for row in scores]
            calls = Fraction(1)
            if policy[0] == 1:
                calls += 1
                if policy[1] == 1:
                    calls += 1
            self.assertLessEqual(calls, previous)
            previous = calls
            if tau == Fraction(1, 4):
                self.assertEqual(policy[0], 0)

    def test_exact_intercepts_and_put_tie(self):
        from collections import Counter
        features = np.zeros((1, 53))
        features[:, 48] = 1.0
        base = np.zeros((3, 53))
        base[0, 48] = 0.125
        case = {"keys": [(0, Fraction())], "features": features,
                "scores": np.array([[0.0, 0.25, -1.0, -1.0, 0.125, -1.0]]),
                "masks": [[True, True, False, False, True, True]]}
        events, initial = compile_events([case], base, Fraction(1, 2), Counter())
        self.assertEqual(initial, [bytearray([1])])
        self.assertEqual(events, [(Fraction(1, 2), 0, 0, 1, 4)])


if __name__ == "__main__":
    unittest.main()
