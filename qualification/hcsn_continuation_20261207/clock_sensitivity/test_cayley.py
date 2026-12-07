"""Global-drive admission, independent Cayley solve and feedback invariants."""
import json
from pathlib import Path
import unittest

import numpy as np

from cayley import cayley_active, rate_admission, step
from midpoint import symmetric_step
from probe_mesh import promoted_model
from operators import ARMS


class CayleyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        cls.tables = np.load(root / "frozen_tables.npz", allow_pickle=False)
        cls.manifest = json.loads((root / "TABLES.json").read_text())

    def test_global_bound_covers_every_arm_and_mesh(self):
        drive = np.linspace(-30, 30, 4097)[None, :]
        for arm in ARMS[:-1]:
            for dt in (.025, .0125, .00625, .003125):
                model = promoted_model(arm, dt, self.tables, self.manifest)
                admitted = rate_admission(model)
                up, down = model.rates(drive)
                self.assertLessEqual(float((up+down).max()), admitted["exit_rate_bound"])
                self.assertGreaterEqual(1-dt*(up+down).max()/(2*admitted["substeps"]), 0.)
                self.assertGreaterEqual(admitted["minimum_stay_bound"], 0.)

    def test_active_event_update_matches_dense_cayley_composition(self):
        rng = np.random.default_rng(880191)
        for arm in ARMS[:-1]:
            model = promoted_model(arm, .025, self.tables, self.manifest)
            admitted = rate_admission(model)
            active = rng.dirichlet(np.ones(26), size=(1, 3))
            up, down = model.rates(np.asarray([[-30., 0., 30.]]))
            got, event = cayley_active(active, up, down, .025, admitted["substeps"])
            for cell in range(3):
                a = np.zeros((27, 27))
                i = np.arange(26)
                a[i, i] = -up[0, cell]-down[0, cell]
                a[i[1:], i[:-1]] = up[0, cell, :-1]
                a[i[:-1], i[1:]] = down[0, cell, 1:]
                a[26, 0] = down[0, cell, 0]
                half = .025/(2*admitted["substeps"])
                matrix = np.linalg.solve(np.eye(27)-half*a, np.eye(27)+half*a)
                expected = np.linalg.matrix_power(matrix, admitted["substeps"]) @ np.r_[active[0, cell], 0.]
                actual = np.r_[got[0, cell], event[0, cell]]
                np.testing.assert_allclose(actual, expected, rtol=0, atol=5e-15)
                self.assertGreaterEqual(actual.min(), 0.)
                self.assertAlmostEqual(float(actual.sum()), 1., places=13)

    def test_feedback_preserves_domain_and_tanh_matches_previous_candidate(self):
        rng = np.random.default_rng(880193)
        for arm in ARMS:
            model = promoted_model(arm, .025, self.tables, self.manifest)
            state = (rng.uniform(-1, 1, (2, 8, 28)) if arm == "tanh" else
                     rng.dirichlet(np.ones(model.state_size), size=(2, 8)))
            params = {"input": rng.normal(0, 20, (8, 5)), "bias": rng.normal(0, 20, 8),
                      "recurrent": rng.normal(0, 2, (8, 24))}
            x = rng.normal(0, 1, (2, 5))
            result, _ = step(model, state, params, x)
            if arm == "tanh":
                np.testing.assert_array_equal(result, symmetric_step(model, state, params, x)[0])
                self.assertLessEqual(float(abs(result).max()), 1.)
            else:
                self.assertGreaterEqual(float(result.min()), 0.)
                np.testing.assert_allclose(result.sum(-1), 1., rtol=0, atol=2e-14)


if __name__ == "__main__":
    unittest.main()
