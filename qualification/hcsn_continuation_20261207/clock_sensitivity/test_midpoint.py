"""Independent dense-exponential and invariant checks for the new integrator."""
import json
from pathlib import Path
import unittest

import numpy as np
from scipy.linalg import expm

from midpoint import symmetric_step, uniformized_active
from probe_mesh import promoted_model


class MidpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        cls.tables = np.load(root / "frozen_tables.npz", allow_pickle=False)
        cls.manifest = json.loads((root / "TABLES.json").read_text())

    def test_uniformization_matches_dense_exponential_and_mass(self):
        rng = np.random.default_rng(880091)
        for arm in ("hcsn", "generic_polynomial", "quadratic_financial"):
            model = promoted_model(arm, .025, self.tables, self.manifest)
            active = rng.dirichlet(np.ones(26), size=(1, 3))
            drive = np.asarray([[-30., 0., 30.]])
            got, event, tail, _ = uniformized_active(model, active, drive, .025)
            up, down = model.rates(drive)
            for cell in range(3):
                generator = np.zeros((27, 27))
                i = np.arange(26)
                generator[i, i] = -up[0, cell] - down[0, cell]
                generator[i[1:], i[:-1]] = up[0, cell, :-1]
                generator[i[:-1], i[1:]] = down[0, cell, 1:]
                generator[26, 0] = down[0, cell, 0]
                exact = expm(.025 * generator) @ np.r_[active[0, cell], 0.]
                actual = np.r_[got[0, cell], event[0, cell]]
                self.assertLess(np.linalg.norm(exact - actual, 1), tail + 2e-14)
                self.assertGreaterEqual(actual.min(), 0.)
                self.assertAlmostEqual(actual.sum(), 1., places=13)

    def test_feedback_step_preserves_admitted_state_domain(self):
        rng = np.random.default_rng(880093)
        for arm in ("hcsn", "financial_polynomial", "generic_financial", "generic_polynomial",
                    "affine_financial", "affine_polynomial", "quadratic_financial", "quadratic_polynomial", "tanh"):
            model = promoted_model(arm, .025, self.tables, self.manifest)
            state = (rng.uniform(-1, 1, (2, 8, 28)) if arm == "tanh" else
                     rng.dirichlet(np.ones(model.state_size), size=(2, 8)))
            params = {"input": rng.normal(0, 1, (8, 5)), "bias": rng.normal(0, 1, 8),
                      "recurrent": rng.normal(0, .1, (8, 24))}
            result, _ = symmetric_step(model, state, params, rng.normal(0, 1, (2, 5)))
            if arm == "tanh":
                self.assertLessEqual(abs(result).max(), 1.)
            else:
                self.assertGreaterEqual(result.min(), 0.)
                np.testing.assert_allclose(result.sum(-1), 1., rtol=0, atol=2e-14)


if __name__ == "__main__":
    unittest.main()
