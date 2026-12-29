"""Regression cases use public development seeds only."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from ..foundation_20261227.compact import CompactProgrammableStem
from ..foundation_20261227.plant_task import audit_trace, make_scenario, run_scenario
from .clock import ClockController, assign_clock, build_bank, predict
from .controller import Controller, causal_target, compile_weights, encode, load, proximal
from .evaluate import OLD, PROTOCOL


class ControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = CompactProgrammableStem(OLD / "compact_checkpoint")
        cls.protocol = json.loads(PROTOCOL.read_bytes())
        cls.weights = {k: np.asarray(v) for k, v in compile_weights().items()}

    @classmethod
    def tearDownClass(cls):
        cls.base.reader.close()

    def test_projection_against_bisection(self):
        rng = np.random.default_rng(680121)
        for n in (1, 8, 64):
            for radius in (0., .3, 1., 4.3):
                raw = rng.normal(size=n) * 4.
                x = proximal(raw, .07, radius)
                lo, hi = 0., 100.
                for _ in range(64):
                    pivot = (lo + hi) / 2
                    if sum(np.clip(abs(raw) - .07 - pivot, 0., 1.)) > radius:
                        lo = pivot
                    else:
                        hi = pivot
                ref = np.sign(raw) * np.clip(abs(raw) - .07 - hi, 0, 1)
                np.testing.assert_allclose(x, ref, atol=2e-12, rtol=0)

    def test_reject_changed_or_malformed_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "weights.json"
            payload = encode(compile_weights())
            pin = hashlib.sha256(payload).hexdigest()
            path.write_bytes(payload)
            for key, value in load(path, pin).items():
                np.testing.assert_array_equal(value, self.weights[key])
                self.assertFalse(value.flags.writeable)
            path.write_bytes(payload + b" ")
            with self.assertRaises(ValueError):
                load(path, pin)
            bad = encode({**compile_weights(), "response": [1.]})
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                load(path, hashlib.sha256(bad).hexdigest())

    def test_unresolved_reversal_and_off_template_fallback(self):
        library = self.weights["templates"]
        history = np.full(32, .5)
        expected = np.r_[.5, np.zeros(32)]
        np.testing.assert_allclose(causal_target(library, history), expected, atol=1e-7)
        changed = np.r_[history, -.5]
        np.testing.assert_allclose(causal_target(library, changed), -.5, atol=1e-7)
        np.testing.assert_allclose(causal_target(library, np.array([.4, -.3])), -.3)

    def test_causal_reset_and_budget(self):
        sc = make_scenario(self.protocol, 2)
        def replay():
            ctrl = Controller(self.base, self.weights)
            _, arrays = run_scenario(sc, ctrl, self.protocol)
            audit_trace(sc, arrays, self.protocol)
            with self.assertRaises(ValueError):
                ctrl((0., 0., .2, 1.))
            return arrays["trace"]
        np.testing.assert_array_equal(replay(), replay())
        ctrl = Controller(self.base, self.weights)
        self.assertEqual(ctrl((.2, .45, .25, 0.))[0], 0.)

    def test_weight_response_matches_plant(self):
        x, v = 0., 0.
        trajectory = []
        for t in range(64):
            v += .1 * (float(t == 0) - .7 * v - .15 * x)
            x += .1 * v
            trajectory.append(x)
        np.testing.assert_allclose(self.weights["response"], trajectory, atol=1e-8, rtol=0)

    def test_clock_weighs_ambiguous_prefix_and_falls_back(self):
        bank = build_bank(self.weights["templates"])
        priors = np.array(assign_clock()).ravel()
        mixed = predict(bank, priors, np.array([.4]))
        self.assertAlmostEqual(mixed[0], .4)
        self.assertTrue(0. < mixed[-1] < .4)
        np.testing.assert_allclose(predict(bank, priors, np.array([.4, .2])), .2)
        np.testing.assert_allclose(predict(bank, priors, np.r_[np.full(23, .4), -.4]), -.4)

    def test_clock_bypass_and_invalid_prior(self):
        with self.assertRaises(ValueError):
            ClockController(self.base, self.weights, np.zeros((25, 4)))
        sc = make_scenario(self.protocol, 3)
        traces = []
        for mode in ("causal", "raw"):
            controller = ClockController(self.base, self.weights, assign_clock(), mode)
            _, arrays = run_scenario(sc, controller, self.protocol)
            audit_trace(sc, arrays, self.protocol)
            traces.append(arrays["trace"])
        np.testing.assert_allclose(*traces, atol=1e-12, rtol=0)


if __name__ == "__main__":
    unittest.main()
