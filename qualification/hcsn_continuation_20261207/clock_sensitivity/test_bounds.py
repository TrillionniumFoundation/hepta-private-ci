"""Arithmetic cancellation and actual finite-operator perturbation checks."""
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "hcsn_rollover_audit_20261206"))
from bounds import (aggregate_age, fp32_error_bound, paired_output_bound,
                    real_head, stable_predict, step_lipschitz)
from operators import ARMS, PhysicalNetwork


def step(model, state, x, params):
    moment = (state @ model.features).reshape(len(state), -1)
    drive = x @ params["input"].T + params["bias"] + moment @ params["recurrent"].T
    return model.step(state, 30 * np.tanh(drive / 30))[0]


class BoundsTest(unittest.TestCase):
    def test_cancellation_and_feature_perturbation(self):
        rng = np.random.default_rng(870091)
        f = rng.normal(size=(73, 24)).astype(np.float32)
        c = rng.normal(size=24).astype(np.float32)
        s = np.geomspace(1e-7, 1, 24).astype(np.float32)
        w = rng.normal(size=25).astype(np.float32)
        exact = real_head(f, w, c, s)
        old = ((f - c) / s) @ w[:-1] + w[-1]
        new = stable_predict(f, w, c, s)
        self.assertTrue(np.all(abs(old.astype(float) - exact) <= fp32_error_bound(f, w, c, s)))
        self.assertTrue(np.all(abs(new.astype(float) - exact) <= abs(old.astype(float) - exact)))
        changed = f + rng.normal(0, 1e-4, f.shape).astype(np.float32)
        other = ((changed - c) / s) @ w[:-1] + w[-1]
        hidden, arithmetic = paired_output_bound(f, changed, w, c, s)
        self.assertTrue(np.all(abs(old.astype(float) - other) <= hidden + arithmetic))

    def test_age_projection_preserves_moments(self):
        rng = np.random.default_rng(870093)
        coarse = PhysicalNetwork("hcsn", .025, np.float64)
        fine = PhysicalNetwork("hcsn", .00625, np.float64)
        state = rng.uniform(size=(3, 8, fine.state_size))
        state /= state.sum(axis=-1, keepdims=True)
        projected = aggregate_age(state, 4)
        np.testing.assert_allclose(projected.sum(-1), state.sum(-1), atol=2e-16)
        np.testing.assert_allclose(projected @ coarse.features, state @ fine.features, atol=2e-15)
        with self.assertRaises(ValueError):
            aggregate_age(state, 3)

    def test_actual_feedback_step_lipschitz_all_arms(self):
        rng = np.random.default_rng(870097)
        params = {"input": rng.normal(size=(8, 5)), "bias": rng.normal(size=8),
                  "recurrent": rng.normal(0, .3, (8, 24))}
        x = rng.normal(size=(4, 5))
        for arm in ARMS:
            model = PhysicalNetwork(arm, .025, np.float64)
            if arm == "tanh":
                p = rng.uniform(-.8, .8, (4, 8, model.state_size))
                q = p + rng.uniform(-1e-3, 1e-3, p.shape)
            else:
                p = rng.uniform(size=(4, 8, model.state_size))
                p /= p.sum(axis=-1, keepdims=True)
                q = p + rng.uniform(0, 1e-3, p.shape)
                q /= q.sum(axis=-1, keepdims=True)
            before = abs(p - q).sum(axis=(1, 2))
            after = abs(step(model, p, x, params) - step(model, q, x, params)).sum(axis=(1, 2))
            bound = step_lipschitz(model, params["recurrent"]) * before
            with self.subTest(arm=arm):
                self.assertTrue(np.all(after <= bound + 1e-13))


if __name__ == "__main__":
    unittest.main()
