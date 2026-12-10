"""Independent finite controls for the exact interval argument."""

from itertools import product
import unittest

from q24_policy_lp import BOUND, Q, native_integer_reference
from q24_feature_envelopes import intervals, largest_sufficient_radius, predicate, trunc


class IntervalControls(unittest.TestCase):
    def test_signed_and_clipped_extrema_equal_all_finite_points(self):
        head = {"input_width": 2, "action_width": 2,
                "weights_q24": [Q // 2, -Q // 3, -Q // 5, Q // 7, 0, 0, 0, 0],
                "bias_q24": [0, 0, 0, Q // 2], "abstain_threshold_q24": Q}
        for center in ([0, 0], [3, -2], [-BOUND + 1, BOUND - 1]):
            for radius in (0, 3):
                observed = []
                coordinates = [range(max(-BOUND, x - radius), min(BOUND, x + radius) + 1) for x in center]
                for values in product(*coordinates):
                    result = native_integer_reference(head, list(values))
                    observed.append(result["action_logits_q24"] + [result["value_q24"], result["uncertainty_q24"]])
                exact = [[min(v[k] for v in observed), max(v[k] for v in observed)] for k in range(4)]
                self.assertEqual(intervals(head, center, radius), exact)

    def test_boundary_tie_and_cross_zero_truncation(self):
        head = {"input_width": 1, "action_width": 2, "weights_q24": [Q, -Q, 0, 0],
                "bias_q24": [0, 0, 0, Q // 2], "abstain_threshold_q24": Q}
        self.assertEqual(largest_sufficient_radius([(head, 0, 1)], [4]), 3)
        self.assertFalse(predicate([(head, 0, 1)], [4], 4))
        self.assertEqual((trunc(Q - 1), trunc(-Q + 1)), (0, 0))
        self.assertGreater((Q - 1) - (-Q + 1), Q)


if __name__ == "__main__":
    unittest.main()
