"""Independent augmented matrix polynomial and full feedback domain checks."""
import json
import math
from pathlib import Path
import unittest

import numpy as np

from midpoint import symmetric_step
from positive_taylor import admission, polynomial_active, step
from operators import ARMS
from probe_mesh import promoted_model


class PositiveTaylorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        cls.tables = np.load(root / "frozen_tables.npz", allow_pickle=False)
        cls.manifest = json.loads((root / "TABLES.json").read_text())

    def test_positive_factors_equal_dense_taylor_polynomials(self):
        rng = np.random.default_rng(880291)
        for arm in ARMS[:-1]:
            model = promoted_model(arm, .025, self.tables, self.manifest)
            limits = admission(model)
            active = rng.dirichlet(np.ones(26), size=(1, 3))
            up, down = model.rates(np.asarray([[-30., 0., 30.]]))
            for order, duration, count in ((1, .0125, limits["half_substeps"]),
                                           (2, .0125, limits["half_substeps"]),
                                           (3, .025, limits["full_substeps"]),
                                           (4, .025, limits["full_substeps"])):
                got, event = polynomial_active(active, up, down, duration, count, order)
                for cell in range(3):
                    a = np.zeros((27, 27)); i = np.arange(26)
                    a[i, i] = -up[0, cell]-down[0, cell]
                    a[i[1:], i[:-1]] = up[0, cell, :-1]
                    a[i[:-1], i[1:]] = down[0, cell, 1:]
                    a[26, 0] = down[0, cell, 0]
                    factor = sum(np.linalg.matrix_power(duration/count*a, k)/math.factorial(k)
                                 for k in range(order+1))
                    expected = np.linalg.matrix_power(factor, count) @ np.r_[active[0, cell], 0.]
                    actual = np.r_[got[0, cell], event[0, cell]]
                    np.testing.assert_allclose(actual, expected, rtol=0, atol=5e-15)
                    self.assertGreaterEqual(float(actual.min()), 0.)
                    self.assertAlmostEqual(float(actual.sum()), 1., places=13)

    def test_feedback_domain_all_arms_and_meshes(self):
        rng = np.random.default_rng(880293)
        for arm in ARMS:
            for dt in (.025, .0125, .00625, .003125):
                model = promoted_model(arm, dt, self.tables, self.manifest)
                state = (rng.uniform(-1, 1, (2, 8, 28)) if arm == "tanh" else
                         rng.dirichlet(np.ones(model.state_size), size=(2, 8)))
                params = {"input": rng.normal(0, 20, (8, 5)), "bias": rng.normal(0, 20, 8),
                          "recurrent": rng.normal(0, 2, (8, 24))}
                x = rng.normal(0, 1, (2, 5))
                for order, half in ((2, 2), (3, 2), (4, 2), (3, 1)):
                    result, _ = step(model, state, params, x, full_order=order, half_order=half)
                    if arm == "tanh":
                        np.testing.assert_array_equal(result, symmetric_step(model, state, params, x)[0])
                    else:
                        self.assertGreaterEqual(float(result.min()), 0.)
                        np.testing.assert_allclose(result.sum(-1), 1., rtol=0, atol=2e-14)


if __name__ == "__main__":
    unittest.main()
