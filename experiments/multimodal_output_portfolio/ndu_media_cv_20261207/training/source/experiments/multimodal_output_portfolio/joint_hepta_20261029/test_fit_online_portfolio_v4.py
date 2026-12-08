"""Complete Q41 target moments retain failures and reject altered populations."""

import copy
import unittest

import numpy as np

from .fit_online_portfolio_v4 import static_training_labels
from .sampled_branch_study_v3 import static_schedules


def rows():
    result = []
    for source in range(4):
        for draw in range(2):
            for choice, actions in enumerate(static_schedules()):
                failure = source == 1 and draw == 0 and choice == 3
                value = -1.07 if failure else .5 + .01 * source - .002 * choice + .001 * draw
                result.append({"case": {"ancestor": "fixture", "phase": "TRAIN_STATIC", "data_role": "TRAIN_STATIC",
                    "source_id": source, "prefix_draw": draw, "future_draw": draw, "choice": choice, "actions": actions},
                    "full_invocation_return": value, "failure": "fixture_failure" if failure else None})
    return result


class OnlineFitTests(unittest.TestCase):
    def test_target_is_complete_mean_risk_and_failed_draw_has_nonzero_mass(self):
        population = rows()
        labels, receipt = static_training_labels(population, "fixture", sources=4, draws=2)
        expected = np.array([row["full_invocation_return"] for row in population]).reshape(4, 2, 41)
        np.testing.assert_array_equal(labels, np.exp(-2 * expected).mean(axis=1))
        self.assertEqual(receipt["requested_cells"], 328)
        self.assertEqual(receipt["failed_requests_retained"], 1)
        self.assertEqual(receipt["failures_by_source_schedule"][1][3], 1)
        self.assertGreater(labels[1, 3], 3.)

    def test_missing_duplicate_nonfinite_wrong_role_and_substituted_action_are_rejected(self):
        original = rows()
        variants = [original[:-1], original + [original[0]]]
        for key, value in (("data_role", "CAL"), ("actions", ("stop",)), ("future_draw", 3)):
            modified = copy.deepcopy(original)
            modified[2]["case"][key] = value
            variants.append(modified)
        modified = copy.deepcopy(original); modified[3]["full_invocation_return"] = float("nan")
        variants.append(modified)
        for variant in variants:
            with self.assertRaises(ValueError):
                static_training_labels(variant, "fixture", sources=4, draws=2)


if __name__ == "__main__":
    unittest.main()
