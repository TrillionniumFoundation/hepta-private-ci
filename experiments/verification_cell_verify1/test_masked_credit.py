"""Independent augmented least-squares and missing-feedback reference checks."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from .masked_credit import ObservedActionRidge, finite_policy_risk_interval
from .model_protocol import digest


def observation(index, features, action, outcome):
    return dict(schema="hepta.observed-action-credit.v1", feature_profile="unit-only",
        features=features, feature_sha256=digest(features), executed_action=action, goal_error=outcome,
        decision_sha256=digest(["unit-decision", index]), outcome_sha256=digest(["unit-outcome", index]),
        source_group="unit/"+str(index))


class ObservedCreditTests(unittest.TestCase):
    def make(self):
        return ObservedActionRidge(width=2, actions=["left", "right"], feature_profile="unit-only",
            parent=[[0.2, -0.1, 0.3], [-0.4, 0.5, -0.2]], regularization=0.7)

    def test_unobserved_output_is_frozen_and_fit_matches_independent_augmented_svd(self):
        model = self.make()
        rows = [observation(0, [1.0, 2.0], "left", False),
                observation(1, [-2.0, 0.3], "left", True), observation(2, [0.0, -1.0], "left", True)]
        for row in rows:
            model.observe(row)
        actual = model.solve()
        np.testing.assert_array_equal(actual[1], model.parent[1])
        x = np.asarray([row["features"]+[1.0] for row in rows])
        augmented = np.vstack([x, np.sqrt(0.7)*np.eye(3)])
        target = np.concatenate([[float(row["goal_error"]) for row in rows], np.sqrt(0.7)*model.parent[0]])
        expected = np.linalg.lstsq(augmented, target, rcond=None)[0]
        np.testing.assert_allclose(actual[0], expected, atol=1e-13, rtol=1e-13)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            model.observe(rows[0])
        corrupted = {**rows[0], "dense_targets": [0.0, 0.0]}
        with self.assertRaisesRegex(ValueError, "no dense fabricated"):
            model.observe(corrupted)

    def test_real_checkpoint_stats_replay_and_continuation_equal_uninterrupted_updates(self):
        rows = [observation(i, [i/3, -i/7], "left" if i%2 else "right", i%3 == 0) for i in range(9)]
        all_rows, half = self.make(), self.make()
        for row in rows:
            all_rows.observe(row)
        for row in rows[:4]:
            half.observe(row)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/"checkpoint.json"
            half.checkpoint(path)
            state = json.loads(path.read_text())
            restored, replay_cost = ObservedActionRidge.restore(state)
            self.assertEqual(replay_cost["observed_rows"], 4)
            for row in rows[4:]:
                restored.observe(row)
            np.testing.assert_array_equal(restored.solve(), all_rows.solve())
            changed = copy.deepcopy(state)
            changed["gram"][0][0][0] += 1
            changed["state_sha256"] = digest({k: v for k, v in changed.items() if k != "state_sha256"})
            with self.assertRaisesRegex(ValueError, "statistics do not match"):
                ObservedActionRidge.restore(changed)

    def test_missing_counterfactual_is_a_risk_interval_not_a_zero_label(self):
        unknown = finite_policy_risk_interval({"left": 0.0, "right": 1.0}, {"left": False, "right": None})
        self.assertEqual((unknown["lower"], unknown["upper"], unknown["unsupported_policy_mass"]), (0.0, 1.0, 1.0))
        observed = finite_policy_risk_interval({"left": 0.25, "right": 0.75}, {"left": False, "right": True})
        self.assertEqual((observed["lower"], observed["upper"]), (0.75, 0.75))


if __name__ == "__main__":
    unittest.main()
