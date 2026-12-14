"""Numerical oracle checks against the native CellHead V1 arithmetic contract."""

import copy
from fractions import Fraction
import random
import unittest

from router_math import Q, native_outputs


def fixture():
    return {
        "input_width": 2,
        "action_width": 2,
        "weights_q24": [Q, Q // 2, -Q // 2, Q, 0, 0, 0, 0],
        "bias_q24": [0, 0, 0, Q // 2],
        "abstain_threshold_q24": Q // 2,
    }


class NativeOutputTests(unittest.TestCase):
    def test_affine_values_and_threshold_equality(self):
        head = fixture()
        self.assertEqual(native_outputs(head, [Q // 2, -Q // 2]),
                         ([Q // 4, -3 * Q // 4], False))
        head["bias_q24"][-1] += 1
        self.assertEqual(native_outputs(head, [Q // 2, -Q // 2]),
                         ([Q // 4, -3 * Q // 4], True))

    def test_single_division_includes_bias_and_rounds_toward_zero(self):
        head = fixture()
        head["weights_q24"] = [1, 0, -1, 0, 0, 0, 0, 0]
        head["bias_q24"][:2] = [-1, 1]
        self.assertEqual(native_outputs(head, [Q - 1, 0]), ([0, 0], False))
        head["weights_q24"][:4] = [Q // 2, Q // 2, -Q // 2, -Q // 2]
        head["bias_q24"][:2] = [0, 0]
        self.assertEqual(native_outputs(head, [1, 3]), ([2, -2], False))

    def test_valid_values_match_exact_rational_arithmetic(self):
        rng = random.Random(1739)
        for _ in range(32):
            width = rng.randrange(1, 9)
            actions = rng.randrange(1, 5)
            features = [rng.randrange(-Q, Q + 1) for _ in range(width)]
            weights = [rng.randrange(-Q // 8, Q // 8 + 1)
                       for _ in range(width * actions)] + [0] * (2 * width)
            biases = [rng.randrange(-Q, Q + 1) for _ in range(actions)] + [0, Q // 2]
            head = {"input_width": width, "action_width": actions,
                    "weights_q24": weights, "bias_q24": biases,
                    "abstain_threshold_q24": Q}
            expected = []
            for action in range(actions):
                value = Fraction(biases[action])
                for index in range(width):
                    value += Fraction(weights[action * width + index], Q) * features[index]
                expected.append(int(value))
            with self.subTest(width=width, actions=actions):
                self.assertEqual(native_outputs(head, features), (expected, False))

    def test_negative_uncertainty_is_not_an_acceptance(self):
        head = fixture()
        head["bias_q24"][-1] = -1
        with self.assertRaisesRegex(ValueError, "uncertainty"):
            native_outputs(head, [0, 0])

    def test_each_weight_and_bias_row_must_be_complete(self):
        for field in ("weights_q24", "bias_q24"):
            for delta in (-1, 1):
                head = fixture()
                head[field] = head[field][:-1] if delta < 0 else head[field] + [0]
                with self.subTest(field=field, delta=delta), self.assertRaises(ValueError):
                    native_outputs(head, [0, 0])

    def test_native_dimensions_and_parameter_ranges(self):
        for field, invalid in (
            ("input_width", 0), ("input_width", 4097), ("input_width", True),
            ("action_width", 0), ("action_width", 17), ("action_width", 2.0),
            ("abstain_threshold_q24", -1), ("abstain_threshold_q24", 8 * Q + 1),
            ("abstain_threshold_q24", False),
        ):
            head = fixture()
            head[field] = invalid
            with self.subTest(field=field, value=invalid), self.assertRaises(ValueError):
                native_outputs(head, [0, 0])
        for field in ("weights_q24", "bias_q24"):
            for invalid in (8 * Q + 1, -8 * Q - 1, 0.5, True):
                head = fixture()
                head[field][0] = invalid
                with self.subTest(field=field, value=invalid), self.assertRaises(ValueError):
                    native_outputs(head, [0, 0])

    def test_feature_range_and_integer_representation(self):
        for features in ([0], [0, 0, 0], [8 * Q + 1, 0], [-8 * Q - 1, 0],
                         [0.5, 0], [True, 0]):
            with self.subTest(features=features), self.assertRaises(ValueError):
                native_outputs(fixture(), features)

    def test_native_numeric_limits_remain_inclusive(self):
        head = fixture()
        head["weights_q24"] = [Q, 0, -Q, 0, 0, 0, 0, 0]
        self.assertEqual(native_outputs(head, [8 * Q, -8 * Q]),
                         ([8 * Q, -8 * Q], False))
        head["weights_q24"][0] += 1
        with self.assertRaisesRegex(ValueError, "output range"):
            native_outputs(head, [8 * Q, 0])
        head = fixture()
        head["weights_q24"][0] = 8 * Q
        self.assertEqual(native_outputs(head, [0, 0]), ([0, 0], False))
        head["abstain_threshold_q24"] = 8 * Q
        head["bias_q24"][-1] = 8 * Q
        self.assertEqual(native_outputs(head, [0, 0]), ([0, 0], False))

    def test_input_objects_are_unchanged(self):
        head = fixture()
        previous = copy.deepcopy(head)
        features = [Q, -Q]
        native_outputs(head, features)
        self.assertEqual(head, previous)
        self.assertEqual(features, [Q, -Q])


if __name__ == "__main__":
    unittest.main()
