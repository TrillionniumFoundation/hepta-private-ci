"""Scientific input-contract, learned artifact, and serving checks."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from task import FAMILIES, SETTINGS, array_digest, digest, episodes, verify_upstream

source = os.environ.get("HEPTA_CELL_SOURCE_ROOT")
if not source:
    raise RuntimeError("HEPTA_CELL_SOURCE_ROOT must point at the pinned original scripts")
verify_upstream(source)
sys.path.insert(0, source)
from hepta_cells.bundle import validate_local_update
from intervention import (encode, evaluate_pair, load_fit, predict, save_fit,
                          structured_outcomes, train_pair)


class MaskFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = episodes(902101, "observed_switch", 110, 12, 8)
        with patch.dict(SETTINGS, mem_steps=3, pred_updates=3):
            cls.models, cls.receipt = train_pair(cls.data, 902101, digest("mask-unit-fixture"))

    def test_transform_preserves_visible_posterior_without_mutating_ledger(self):
        for family in FAMILIES:
            data = episodes(902102, family, 110, 64, 16)
            before = array_digest(data)
            expected = structured_outcomes(data["history"])
            for mode in ("raw", "masked", "event"):
                transformed = encode(data["history"], mode)
                np.testing.assert_array_equal(structured_outcomes(transformed), expected)
                self.assertFalse(np.shares_memory(transformed, data["history"]))
            self.assertEqual(array_digest(data), before)

    def test_actual_model_nuisance_and_event_idle_invariance(self):
        report, _ = evaluate_pair(self.models, self.data)
        checks = report["mechanism_checks"]
        for mode in ("masked", "event"):
            self.assertEqual(checks["nuisance"][mode], dict(max_probability_difference=0., action_mismatches=0))
        self.assertEqual(checks["event_idle_extension_probability_difference"], 0.)

    def test_action_driven_counterexample_is_not_distinguishable_after_transform(self):
        # Different generator: unseen action causally multiplies the mode.
        history = np.array([[[1., 1., 1., 0.], [1., 0., 0., 0.]],
                            [[1., 1., 1., 0.], [-1., 0., 0., 0.]]])
        final_mode = history[:, 1, 0]  # Known initial mode +1 in this counterexample.
        self.assertFalse(np.array_equal(history[0], history[1]))
        self.assertEqual(set(final_mode), {-1., 1.})
        for mode in ("masked", "event"):
            probabilities = predict(self.models["pred_" + mode], history, mode)
            np.testing.assert_array_equal(probabilities[0], probabilities[1])
            decision = np.argmax(probabilities[:, 1], axis=1)
            self.assertEqual(np.mean(decision == ((final_mode+1)/2)), .5)

    def test_candidate_contract_cannot_be_silently_reinterpreted(self):
        with self.assertRaisesRegex(ValueError, "another input encoding"):
            predict(self.models["pred_raw"], self.data["history"], "masked")
        parent = self.models["pred_raw_parent"].bundle
        fields = {**self.models["pred_raw"].bundle.components,
                  "encoder": self.models["pred_masked"].bundle.components["encoder"]}
        candidate = parent.successor("artifact:invalid:profile-change", fields,
                                     digest("data"), digest("rule"), digest("evaluation"))
        with self.assertRaisesRegex(ValueError, "frozen components"):
            validate_local_update("stateful_temporal", parent, candidate, "kernel_and_heads")

    def test_independent_flat_fit_and_roundtrip_preserve_outputs(self):
        for mode in ("masked", "event"):
            self.assertEqual(self.receipt["flat_" + mode]["max_parameter_difference"], 0.)
            for name, value in self.models["pred_raw_parent"].kernel._model.params.items():
                np.testing.assert_array_equal(value, self.models["pred_" + mode + "_parent"].kernel._model.params[name])
        with tempfile.TemporaryDirectory() as folder:
            save_fit(folder, self.models)
            restored = load_fit(folder)
            _, before = evaluate_pair(self.models, self.data)
            _, after = evaluate_pair(restored, self.data)
            self.assertEqual(set(before), set(after))
            for key in before:
                np.testing.assert_array_equal(before[key], after[key])

    def test_evaluator_truth_cannot_change_action_or_probability_outputs(self):
        altered = {key: value.copy() for key, value in self.data.items()}
        for key in ("goal", "outcome"):
            altered[key] = 1-altered[key]
        altered["optimal_action"] *= -1
        altered["final_mode"] *= -1
        _, before = evaluate_pair(self.models, self.data)
        _, after = evaluate_pair(self.models, altered)
        for key in before:
            np.testing.assert_array_equal(before[key], after[key])

    def test_bound_kernel_streaming_matches_encoded_batch_after_json_roundtrip(self):
        for mode in ("raw", "masked", "event"):
            kernel = self.models["pred_" + mode].kernel
            history = encode(self.data["history"][:3], mode)
            for row, observations in enumerate(history):
                episode = "mask-test:" + str(row)
                state = kernel.initial_state(episode)
                for cursor, observation in enumerate(observations):
                    state = kernel.observe(state, observation, episode_id=episode, cursor=cursor)
                    state = json.loads(json.dumps(state))
                retained = json.dumps(state, sort_keys=True)
                for action in (-1., 1.):
                    expected = kernel._model.forward(observations[None], np.array([[action]]))[0]
                    np.testing.assert_allclose(kernel.predict(state, [action], episode_id=episode),
                                               expected, atol=1e-12, rtol=0)
                self.assertEqual(json.dumps(state, sort_keys=True), retained)

    def test_event_compression_rejects_later_feedback_and_multiple_flips(self):
        history = self.data["history"].copy()
        history[:, 1, 2] = 1
        with self.assertRaisesRegex(ValueError, "single-flip task"):
            encode(history, "event")
        history = self.data["history"].copy()
        history[:, 1:3, 3] = 1
        with self.assertRaisesRegex(ValueError, "single-flip task"):
            encode(history, "event")


if __name__ == "__main__":
    unittest.main()
