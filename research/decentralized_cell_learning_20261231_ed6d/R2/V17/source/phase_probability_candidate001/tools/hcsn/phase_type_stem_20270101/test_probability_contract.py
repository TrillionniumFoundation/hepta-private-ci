"""Finite admission controls; no compiled HIA arithmetic is substituted or run."""
from dataclasses import replace
import json
import unittest

import numpy as np

from .model import Model, _checked_evidence
from .native import NativePhaseStep


class ProbabilityContractTests(unittest.TestCase):
    def setUp(self):
        self.model = Model.authored(1., {"sensor": .75})
        self.initial = self.model.initial()

    def _state(self, probabilities):
        return replace(self.initial, probabilities=np.array(probabilities, dtype=np.float64))

    def _reject_in_model_and_native_entry(self, probabilities):
        state = self._state(probabilities)
        with self.assertRaises(ValueError):
            self.model.validate(state)
        # Only exercise the unchanged adapter's real pre-entry checks. No library
        # or arithmetic attributes are installed: reaching one fails this test.
        native = object.__new__(NativePhaseStep)
        native.calls, native.updates = 0, 0
        arrays = (state.probabilities, np.eye(4), np.full(4, .5))
        before = tuple(array.tobytes() for array in arrays)
        with self.assertRaises(ValueError):
            native.advance(*arrays)
        self.assertEqual(vars(native), {"calls": 0, "updates": 0})
        self.assertEqual(tuple(array.tobytes() for array in arrays), before)

    def test_inclusive_mass_boundary_and_corners_preserve_state_bytes(self):
        tau = 2.0**-46
        vectors = [
            [.25 + error, .25, .25, .25] for error in (0., tau, -tau)
        ] + np.eye(4).tolist() + [[1., -0., 0., 0.]]
        for probabilities in vectors:
            with self.subTest(probabilities=probabilities):
                state = self._state(probabilities)
                before = state.probabilities.tobytes()
                self.model.validate(state)
                restored = self.model.restore(self.model.checkpoint(state))
                self.assertEqual(restored.probabilities.tobytes(), before)
                self.assertEqual(state.probabilities.tobytes(), before)
                self.assertFalse(state.probabilities.flags.writeable)

    def test_mass_just_outside_native_bound_is_rejected_before_arithmetic(self):
        tau, ulp_at_one = 2.0**-46, 2.0**-52
        for error in (tau + ulp_at_one, -tau - ulp_at_one, 2.0**-42, -2.0**-42):
            with self.subTest(error=error):
                self._reject_in_model_and_native_entry([.25 + error, .25, .25, .25])

    def test_component_bounds_are_independent_of_mass_tolerance(self):
        for probabilities in ([1. + 2.0**-52, 0., 0., 0.],
                              [-2.0**-52, 1., 0., 0.]):
            with self.subTest(probabilities=probabilities):
                self._reject_in_model_and_native_entry(probabilities)

    def test_public_state_consumers_reject_without_normalizing(self):
        state = self._state([.25 + 2.0**-42, .25, .25, .25])
        before = state.probabilities.tobytes()
        consumers = (
            lambda: self.model.validate(state),
            lambda: self.model.forecast(state, 0.),
            lambda: self.model.advance(state, 0.),
            lambda: self.model.observe(state, 1, "sensor", 0.),
            lambda: self.model.observe_many(state, {"sensor": 1}, 0.),
            lambda: self.model.checkpoint(state),
        )
        for index, consume in enumerate(consumers):
            with self.subTest(consumer=index), self.assertRaises(ValueError):
                consume()
            self.assertEqual(state.probabilities.tobytes(), before)
        document = json.loads(self.model.checkpoint(self.initial))
        document["probabilities"] = state.probabilities.tolist()
        raw = json.dumps(document, sort_keys=True, separators=(",", ":")).encode("ascii")
        with self.assertRaises(ValueError):
            self.model.restore(raw)
        self.assertEqual(state.probabilities.tobytes(), before)

    def test_evidence_uses_the_same_strict_upper_bound(self):
        tau = 2.0**-46
        for evidence in (2.0**-1074, 1., 1. + tau):
            with self.subTest(accepted=evidence):
                self.assertEqual(_checked_evidence(evidence), evidence)
        for evidence in (0., -2.0**-1074, 1. + tau + 2.0**-52, 1. + 2.0**-42):
            with self.subTest(rejected=evidence), self.assertRaises(ArithmeticError):
                _checked_evidence(evidence)

    def test_previous_runtime_state_is_not_silently_migrated(self):
        previous_runtime = "ae7d31f0a71ad8734af39e203930b322a46202cba63d5969a0d4e8aba5e0facd"
        old = replace(self.initial, runtime_id=previous_runtime)
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.model.validate(old)
        document = json.loads(self.model.checkpoint(self.initial))
        document["runtime_id"] = previous_runtime
        raw = json.dumps(document, sort_keys=True, separators=(",", ":")).encode("ascii")
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.model.restore(raw)
        self.assertEqual(Model.loads(self.model.dumps()).identity, self.model.identity)


if __name__ == "__main__":
    unittest.main()
