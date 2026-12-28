"""Data-flow, action-binding and artifact tests for the new experiment."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from task import SETTINGS, digest, episodes, verify_upstream


source = os.environ.get("HEPTA_CELL_SOURCE_ROOT")
if not source:
    raise RuntimeError("HEPTA_CELL_SOURCE_ROOT must identify the pinned b983 scripts")
verify_upstream(source)
sys.path.insert(0, source)
from models import (choose, evaluate, load_models, save_models, stateful_readback,
                    structured_outcomes, train)


class ComplementarityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = episodes(902001, "constant_mode", 100, 12, 3)
        # A tiny non-confirmatory integration fixture; never uses official seeds.
        with patch.dict(SETTINGS, {"mem_steps": 3, "pred_updates": 3}):
            cls.models, cls.training = train(cls.data, 902001, digest("unit-fixture"))

    def test_physical_action_binding_and_order(self):
        goals = np.eye(2)[[0, 0, 1, 1]]
        outcomes = np.asarray([[[0, 1], [1, 0]], [[1, 0], [0, 1]],
                               [[0, 1], [1, 0]], [[1, 0], [0, 1]]], dtype=float)
        expected = np.array([1, -1, -1, 1])
        np.testing.assert_array_equal(choose(goals, outcomes), expected)
        np.testing.assert_array_equal(choose(goals, outcomes[:, ::-1], (1, -1)), expected)
        np.testing.assert_array_equal(choose(goals, outcomes[:, ::-1]), -expected)
        np.testing.assert_array_equal(choose(np.full((4, 2), 0.5), outcomes), [-1] * 4)

    def test_factual_calibration_and_visible_switch_reconstruct_dynamics(self):
        data = episodes(902002, "observed_switch", 100, 64, 7)
        history = data["history"]
        initial = np.sign(history[:, 0, 0] * history[:, 0, 1]).astype(int)
        final = initial * np.where(history[:, :, 3].sum(axis=1) == 1, -1, 1)
        np.testing.assert_array_equal(final, data["final_mode"])
        np.testing.assert_array_equal((final * data["action"][:, 0] + 1) // 2, data["outcome"])
        self.assertEqual(set(data["action"][:, 0]), {-1.0, 1.0})
        self.assertTrue(np.all(history[:, 1:, 2] == 0))

    def test_given_physics_filter_uses_only_available_observations_and_flips(self):
        history = np.array([[[-1., -1., 1., 0.], [1., 0., 0., 1.]]])
        expected = np.array([[[0., 1.], [1., 0.]]])
        np.testing.assert_allclose(structured_outcomes(history), expected)
        history[:, :, 2] = 0
        np.testing.assert_array_equal(structured_outcomes(history), np.full((1, 2, 2), 0.5))
        with self.assertRaises(ValueError):
            structured_outcomes(np.full((1, 2, 4), np.nan))

    def test_evaluator_labels_never_reach_action_selection(self):
        _, raw = evaluate(self.models, self.data)
        altered = {key: value.copy() for key, value in self.data.items()}
        for key in ("goal", "outcome"):
            altered[key] = 1 - altered[key]
        altered["optimal_action"] *= -1
        altered["final_mode"] *= -1
        _, after = evaluate(self.models, altered)
        for key in raw:
            np.testing.assert_array_equal(raw[key], after[key])

    def test_distinct_input_sources_are_used_separately(self):
        _, raw = evaluate(self.models, self.data)
        changed_goal = {**self.data, "cue": -self.data["cue"]}
        _, goal_raw = evaluate(self.models, changed_goal)
        np.testing.assert_array_equal(raw["pred_probabilities"], goal_raw["pred_probabilities"])
        changed_history = {**self.data, "history": np.zeros_like(self.data["history"])}
        _, history_raw = evaluate(self.models, changed_history)
        np.testing.assert_array_equal(raw["mem_probabilities"], history_raw["mem_probabilities"])

    def test_independent_flat_training_and_artifact_roundtrip(self):
        self.assertEqual(self.training["flat_max_parameter_difference"], 0.0)
        with tempfile.TemporaryDirectory() as folder:
            save_models(folder, self.models)
            restored = load_models(folder)
            _, before = evaluate(self.models, self.data)
            _, after = evaluate(restored, self.data)
            for key in before:
                np.testing.assert_array_equal(before[key], after[key])
            header = Path(folder) / "MODELS.json"
            changed = json.loads(header.read_text())
            changed["mem_candidate"]["identity"] = "a" * 64
            header.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "identity changed"):
                load_models(folder)

    def test_streaming_state_preserved_through_predict_and_json_roundtrip(self):
        results = stateful_readback(self.models, self.data, rows=4)
        self.assertTrue(all(r["cursor"] == 3 and r["prediction_preserved_state"]
                            and r["retained_goal_equal"] and r["max_logit_difference"] <= 1e-12
                            for r in results))


if __name__ == "__main__":
    unittest.main()
