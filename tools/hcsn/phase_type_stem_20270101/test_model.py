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


if __name__ == "__main__":
    unittest.main()
