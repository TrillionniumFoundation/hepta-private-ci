"""Regression checks for qualification comparisons with finite complete traces."""

import copy
import unittest

from .model import StemCell
from .protocol import protocol
from .qualify import compare, evaluate


class QualificationComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        contract = protocol()
        cls.budgets = contract["budgets"]
        cls.rows = evaluate(StemCell.direct(scope="qualification-comparison"), contract["cases"])

    def assert_rejected(self, left, right):
        try:
            result = compare(left, right, self.budgets)
        except ValueError:
            return
        self.assertFalse(result["passed"])

    def test_complete_finite_reference_passes(self):
        result = compare(self.rows, copy.deepcopy(self.rows), self.budgets)
        self.assertTrue(result["passed"])
        self.assertEqual(result["event_count"], 54)
        self.assertEqual(result["actions_agree"], 54)
        for field in ("maximum_state_error", "maximum_feature_error", "maximum_head_error"):
            self.assertEqual(result[field], 0.)

    def test_empty_and_incomplete_traces_are_rejected(self):
        self.assert_rejected([], [])
        self.assert_rejected(self.rows[:-1], self.rows[:-1])
        for mutation in ("empty_trace", "missing_event", "missing_reference"):
            with self.subTest(mutation=mutation):
                bad = copy.deepcopy(self.rows)
                if mutation == "empty_trace":
                    bad[0]["reference"] = []
                elif mutation == "missing_event":
                    bad[0]["reference"].pop()
                else:
                    del bad[0]["reference"]
                self.assert_rejected(bad, bad)

    def test_nonfinite_trace_values_are_rejected(self):
        for field in ("state", "features", "heads"):
            for invalid in (float("nan"), float("inf"), -float("inf")):
                for side in ("left", "right", "both"):
                    with self.subTest(field=field, invalid=invalid, side=side):
                        left, right = copy.deepcopy(self.rows), copy.deepcopy(self.rows)
                        selected = [left, right] if side == "both" else [left if side == "left" else right]
                        for rows in selected:
                            value = rows[0]["reference"][0][field]
                            if field == "heads":
                                value[0][0] = invalid
                            else:
                                value[0] = invalid
                        self.assert_rejected(left, right)

    def test_wrong_shapes_reject_even_if_both_sides_agree(self):
        for field in ("state", "features", "heads"):
            for side in ("right", "both"):
                with self.subTest(field=field, side=side):
                    left, right = copy.deepcopy(self.rows), copy.deepcopy(self.rows)
                    selected = [left, right] if side == "both" else [right]
                    for rows in selected:
                        value = rows[0]["reference"][0][field]
                        if field == "heads":
                            for row in value:
                                row.pop()
                        else:
                            value.pop()
                    self.assert_rejected(left, right)

    def test_feature_error_is_an_actual_gate(self):
        bad = copy.deepcopy(self.rows)
        scale = max(self.budgets["hia_max_abs_state_error"],
                    self.budgets["hia_max_abs_head_error"],
                    self.budgets.get("hia_max_abs_feature_error", 0.))
        bad[0]["reference"][0]["features"][-1] += 5 * scale
        result = compare(self.rows, bad, self.budgets)
        self.assertGreater(result["maximum_feature_error"], scale)
        self.assertEqual(result["maximum_state_error"], 0.)
        self.assertEqual(result["maximum_head_error"], 0.)
        self.assertFalse(result["passed"])

    def test_case_identity_and_action_agreement_remain_required(self):
        swapped = copy.deepcopy(self.rows)
        swapped[0], swapped[1] = swapped[1], swapped[0]
        self.assert_rejected(self.rows, swapped)
        changed = copy.deepcopy(self.rows)
        original = changed[0]["reference"][0]["action"]
        changed[0]["reference"][0]["action"] = "OBSERVE" if original != "OBSERVE" else "WAIT"
        result = compare(self.rows, changed, self.budgets)
        self.assertEqual(result["actions_agree"], 53)
        self.assertFalse(result["passed"])


if __name__ == "__main__":
    unittest.main()

