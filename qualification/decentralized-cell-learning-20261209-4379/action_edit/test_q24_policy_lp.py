"""Algorithm controls, not task-utility evidence."""

import unittest

from q24_policy_lp import Q, coordinates, native_integer_reference, rounded_delta, solve_proposal


def head(width=1):
    return {"input_width": width, "action_width": 2, "expected_head_digest": "source-bound-by-native-driver",
            "weights_q24": [0] * (4 * width), "bias_q24": [Q // 4, -Q // 4, 0, Q // 2],
            "abstain_threshold_q24": Q}


class ArithmeticControls(unittest.TestCase):
    def test_single_accumulator_and_signed_truncation(self):
        h = head(2)
        h["weights_q24"][:4] = [Q // 2, Q // 2, -Q // 2, -Q // 2]
        h["bias_q24"][:2] = [0, 0]
        self.assertEqual(native_integer_reference(h, [1, 1])["action_logits_q24"], [1, -1])
        h["weights_q24"][:4] = [9 * Q // 10, 0, -9 * Q // 10, 0]
        result = native_integer_reference(h, [1, 0])
        self.assertEqual((result["action_logits_q24"], result["unique_action"]), ([0, 0], None))

    def test_signed_increment_nearest_even(self):
        self.assertEqual([rounded_delta(v / Q) for v in [0.5, 1.5, 2.5, -0.5, -1.5, -2.5]],
                         [0, 2, 2, 0, -2, -2])
        with self.assertRaises(ValueError):
            rounded_delta(float("nan"))

    def test_mask_alias_and_boolean_rejected(self):
        for mask in [[{"kind": "feature", "index": 0}] * 2,
                     [{"kind": "bias"}, {"kind": "feature", "index": 0}],
                     [{"kind": "feature", "index": True}]]:
            with self.assertRaises(ValueError):
                coordinates(mask, 2)

    def test_feasible_target_and_guard_actual_integer_reference(self):
        plan, report = solve_proposal(head(), [{"kind": "feature", "index": 0}],
            [{"request_id": "guard", "features_q24": [Q], "maximum_logit_change_q24": Q}],
            [{"request_id": "target", "features_q24": [-Q], "action_index": 1, "minimum_margin_q24": 1024}])
        self.assertIsNotNone(plan)
        self.assertEqual((report["outcome"], report["failures"], report["native_head_forwards"]),
                         ("reference_pass", [], 0))
        self.assertEqual([r["after"]["unique_action"] for r in report["integer_reference_checks"]], [0, 1])

    def test_conflicting_same_input_is_not_exact_infeasibility_claim(self):
        plan, report = solve_proposal(head(), [{"kind": "feature", "index": 0}],
            [{"request_id": "guard", "features_q24": [Q], "maximum_logit_change_q24": Q}],
            [{"request_id": "target", "features_q24": [Q], "action_index": 1, "minimum_margin_q24": 1024}])
        self.assertEqual((plan, report["outcome"], report["exact_infeasibility_claim"]), (None, "no_proposal", False))


if __name__ == "__main__":
    unittest.main()
