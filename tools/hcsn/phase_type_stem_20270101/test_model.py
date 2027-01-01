"""Independent numerical and lifecycle checks, without task-score tuning."""
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from scipy.linalg import expm

from .model import Model


class PhaseTests(unittest.TestCase):
    def setUp(self):
        self.model = Model.authored(1., {"coarse": .62, "precise": .93})

    def test_matrix_exponential_across_physical_scales(self):
        for rate in (.03125, 1., 32.):
            model = self.model.edit(rate=rate)
            generator = np.zeros((4, 4))
            for i in range(4):
                generator[i, i], generator[i, (i+1) % 4] = -rate, rate
            for a in (0., 1e-20, 1e-12, .01, .499999, .5, .500001, 1., 7., 39.99, 40., 100.):
                matrix = model.transition_matrix(a / rate)
                reference = expm(generator * (a / rate))
                np.testing.assert_allclose(matrix, reference, atol=3e-14, rtol=2e-13)
                self.assertGreaterEqual(float(matrix.min()), 0.)
                np.testing.assert_allclose(matrix.sum(axis=1), 1., atol=3e-15)

    def test_semigroup_and_readonly_forecast(self):
        state, _ = self.model.observe(self.model.initial(), 1, "precise", .3)
        original = self.model.checkpoint(state)
        for first, second in ((.001, .003), (.25, .5), (2.1, 7.3), (0., 100.)):
            combined = self.model.forecast(state, first + second)
            split = self.model.forecast(self.model.advance(state, first), second)
            np.testing.assert_allclose(combined.probabilities, split.probabilities, atol=3e-15)
        self.assertEqual(original, self.model.checkpoint(state))

    def test_phase_age_is_not_reducible_to_binary_marginal(self):
        initial = self.model.initial()
        early = replace(initial, probabilities=np.array([1., 0., 0., 0.]))
        late = replace(initial, probabilities=np.array([0., 1., 0., 0.]))
        self.assertEqual(self.model.forecast(early, 0.).probability_plus, 1.)
        self.assertEqual(self.model.forecast(late, 0.).probability_plus, 1.)
        self.assertGreater(self.model.forecast(early, .5).probability_plus,
                           self.model.forecast(late, .5).probability_plus + .2)

    def test_simultaneous_independent_sensors(self):
        initial = self.model.initial()
        joint, evidence = self.model.observe_many(initial, {"coarse": -1, "precise": 1}, .7)
        first, e1 = self.model.observe(initial, -1, "coarse", .7)
        second, e2 = self.model.observe(first, 1, "precise", 0.)
        np.testing.assert_allclose(joint.probabilities, second.probabilities, atol=3e-16)
        self.assertAlmostEqual(evidence, e1 * e2, places=15)
        self.assertEqual((joint.cursor, second.cursor), (1, 2))

    def test_edit_requires_replay_and_preserves_unedited_bytes(self):
        parent_bytes = self.model.dumps()
        state, _ = self.model.observe(self.model.initial(), -1, "coarse", .4)
        candidate = self.model.edit(rate=2., accuracy_by_sensor={"precise": .875})
        self.assertEqual(candidate.parent, self.model.identity)
        np.testing.assert_array_equal(candidate.emission[0], self.model.emission[0])
        self.assertNotEqual(candidate.identity, self.model.identity)
        with self.assertRaises(ValueError):
            candidate.observe(state, 1, "precise", .1)
        with self.assertRaises(ValueError):
            candidate.restore(self.model.checkpoint(state))
        self.assertEqual(parent_bytes, self.model.dumps())
        rollback = Model.loads(parent_bytes)
        restored = rollback.restore(self.model.checkpoint(state))
        self.assertEqual(rollback.checkpoint(restored), self.model.checkpoint(state))

    def test_split_has_independent_dynamic_state(self):
        state, _ = self.model.observe(self.model.initial(), 1, "coarse", .2)
        copy = Model.loads(self.model.dumps())
        clone = copy.restore(self.model.checkpoint(state))
        old = self.model.checkpoint(state)
        daughter, _ = copy.observe(clone, -1, "precise", .3)
        self.assertEqual(self.model.checkpoint(state), old)
        self.assertNotEqual(copy.checkpoint(daughter), old)
        with self.assertRaises(ValueError):
            daughter.probabilities[0] = 0.
        with self.assertRaises(ValueError):
            self.model.emission.flags.writeable = True

    def test_bad_observations_clocks_and_states(self):
        initial = self.model.initial()
        for dt in (-1., math.inf, math.nan, True, 1j):
            with self.assertRaises(ValueError):
                self.model.observe(initial, 1, "coarse", dt)
        for observation in (0, 2, True, 1., "1"):
            with self.assertRaises(ValueError):
                self.model.observe(initial, observation, "coarse", 0.)
        for p in ([.2] * 4, [-.1, .4, .4, .3], [math.nan, 0., 0., 1.]):
            with self.assertRaises(ValueError):
                self.model.forecast(replace(initial, probabilities=np.array(p)), .5)
        with self.assertRaises(ValueError):
            self.model.observe(initial, 1, "unknown", .2)

    def test_serialized_mutation_and_duplicate_key_rejected(self):
        document = json.loads(self.model.dumps())
        document["rate_f32_le"] = np.float32(2.).tobytes().hex()
        with self.assertRaises(ValueError):
            Model.loads(json.dumps(document, sort_keys=True, separators=(",", ":")).encode())
        raw = self.model.dumps()
        with self.assertRaises(ValueError):
            Model.loads(b'{"schema":"shadow",' + raw[1:])
        with self.assertRaises(ValueError):
            Model.loads(raw + b" ")

    def test_cold_process_consumes_actual_stored_weights_and_state(self):
        model = self.model.edit(rate=.75)
        state = model.initial()
        for y, sensor, dt in ((1, "coarse", .2), (-1, "precise", .7), (1, "coarse", 1.2)):
            state, _ = model.observe(state, y, sensor, dt)
        expected, _ = model.observe(state, -1, "precise", .45)
        script = (
            "from pathlib import Path; import sys; "
            "from tools.hcsn.phase_type_stem_20270101.model import Model; "
            "p=Path(sys.argv[1]); m=Model.loads((p/'model.json').read_bytes()); "
            "s=m.restore((p/'state.json').read_bytes()); "
            "s,e=m.observe(s,-1,'precise',.45); "
            "(p/'result.json').write_bytes(m.checkpoint(s))"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "model.json").write_bytes(model.dumps())
            (root / "state.json").write_bytes(model.checkpoint(state))
            subprocess.run([sys.executable, "-B", "-c", script, str(root)], check=True,
                           env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[3])},
                           capture_output=True, text=True, timeout=20)
            self.assertEqual((root / "result.json").read_bytes(), model.checkpoint(expected))


    def test_tiny_constructor_emissions_are_rejected_before_observation(self):
        tiny = float(np.nextafter(np.float32(0.), np.float32(1.)))
        sensors = tuple(f"sensor{i:02d}" for i in range(16))
        channel = np.array([[1-tiny, 1-tiny, tiny, tiny],
                            [tiny, tiny, 1-tiny, 1-tiny]], dtype="<f4")
        emission = np.repeat(channel[None, :, :], len(sensors), axis=0)
        with self.assertRaisesRegex(ValueError, "stored emissions"):
            Model(np.array([1.], dtype="<f4"), sensors, emission)

    def test_sixteen_extreme_supported_sensors_retain_positive_evidence(self):
        maximum = float(np.nextafter(np.float32(1.), np.float32(0.)))
        model = Model.authored(1., {f"sensor{i:02d}": maximum for i in range(16)})
        reversed_model = Model(model.rate, model.sensors, model.emission[:, ::-1, :], parent=model.identity)
        for candidate, phase in ((model, 2), (reversed_model, 0)):
            with self.subTest(reversed_weights=phase == 0):
                probabilities = np.eye(4)[phase]
                state = replace(candidate.initial(), probabilities=probabilities)
                observations = {sensor: 1 for sensor in candidate.sensors}
                with np.errstate(all="raise"):
                    updated, evidence = candidate.observe_many(state, observations, 0.)
                    mixed, joint_evidence = candidate.observe_many(
                        candidate.initial(), {sensor: 1 if i < 8 else -1
                                              for i, sensor in enumerate(candidate.sensors)}, 0.)
                self.assertEqual(evidence, math.ldexp(1., -384))
                np.testing.assert_array_equal(updated.probabilities, probabilities)
                self.assertGreater(joint_evidence, 0.)
                np.testing.assert_array_equal(mixed.probabilities, np.full(4, .25))

    def test_positive_elapsed_must_advance_absolute_clock(self):
        state = replace(self.model.initial(), physical_time=1e16,
                        probabilities=np.array([1., 0., 0., 0.]))
        original = self.model.checkpoint(state)
        calls = (("forecast", lambda: self.model.forecast(state, 1.)),
                 ("delayed_forecast", lambda: self.model.forecast(state, 0., delay=1.)),
                 ("advance", lambda: self.model.advance(state, 1.)),
                 ("observe", lambda: self.model.observe(state, 1, "coarse", 1.)),
                 ("observe_many", lambda: self.model.observe_many(state, {"coarse": 1}, 1.)))
        for name, call in calls:
            with self.subTest(operation=name), self.assertRaisesRegex(ValueError, "clock resolution"):
                call()
        self.assertEqual(self.model.checkpoint(state), original)
        advanced = self.model.advance(state, 2.)
        self.assertGreater(advanced.physical_time, state.physical_time)
        simultaneous, _ = self.model.observe(state, 1, "coarse", 0.)
        self.assertEqual(simultaneous.physical_time, state.physical_time)
        self.assertEqual(simultaneous.cursor, state.cursor + 1)

    def test_noop_and_same_f32_edits_preserve_identity_and_state(self):
        state, _ = self.model.observe(self.model.initial(), 1, "coarse", .4)
        raw = self.model.checkpoint(state)
        expected, expected_evidence = self.model.observe(state, -1, "precise", .2)
        proposals = (self.model.edit(),
                     self.model.edit(rate=np.nextafter(float(self.model.rate[0]), math.inf)),
                     self.model.edit(accuracy_by_sensor={
                         "precise": np.nextafter(self.model.accuracy_by_sensor["precise"], math.inf)}))
        for proposal in proposals:
            self.assertEqual(proposal.identity, self.model.identity)
            self.assertEqual(proposal.parent, self.model.identity)
            self.assertEqual(proposal.checkpoint(proposal.restore(raw)), raw)
            actual, evidence = proposal.observe(state, -1, "precise", .2)
            self.assertEqual((proposal.checkpoint(actual), evidence),
                             (self.model.checkpoint(expected), expected_evidence))


if __name__ == "__main__":
    unittest.main()
