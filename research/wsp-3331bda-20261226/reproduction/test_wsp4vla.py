"""Independent augmented least-squares oracle and intervention controls."""
import unittest

import numpy as np

if __package__:
    from .wsp4vla import protected_delta
    from .compare_projection import gradient_baselines, outcomes
else:
    from wsp4vla import protected_delta
    from compare_projection import gradient_baselines, outcomes


class ProtectedEditTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(221)
        self.w = rng.normal(size=(3, 9))
        self.c = rng.normal(size=(10, 9))
        self.x = rng.normal(size=(2, 10, 9))
        self.scene = rng.normal(size=(3, 9))
        self.wrist = rng.normal(size=(6, 9))

    def test_against_augmented_least_squares(self):
        for q in (1, 2):
            for strength in (0., 2.):
                p = self.x[:q]
                x = p.reshape(-1, 9)
                k = np.vstack((self.c, self.scene, self.wrist))
                scale_rows = np.vstack((x, *([self.scene] * q)))
                lo = sorted(np.linalg.norm(scale_rows, axis=1))[(len(scale_rows)-1)//2]
                target = (np.tile(self.c, (q, 1)) - x) @ self.w.T
                a = np.vstack((x / np.sqrt(q), k * np.sqrt(strength), lo * np.eye(9)))
                b = np.vstack((target / np.sqrt(q), np.zeros((len(k) + 9, 3))))
                expected = np.linalg.lstsq(a, b, rcond=None)[0].T
                kwargs = dict(scene=self.scene, wrist=self.wrist, protection=strength)
                d = protected_delta(self.w, p, self.c, **kwargs, precision="reference")
                np.testing.assert_allclose(d, expected, atol=1e-12, rtol=1e-12)
                half = protected_delta(self.w, p, self.c, **kwargs)
                self.assertEqual(half.dtype, np.float16)
                np.testing.assert_allclose(half, expected, atol=2e-6, rtol=1e-3)

    def test_lower_median_q_normalization_and_identity(self):
        # lambda = 1, H = 1 + 9 + 2*(4 + 4) + 1, RHS = 1 - 3.
        x = np.array([[1.], [3.]])
        c = np.array([[2.], [2.]])
        for p in (x, np.stack([x, x])):
            d = protected_delta([[1.]], p, c, precision="reference")
            np.testing.assert_allclose(d, [[-2/27]], atol=1e-12)
        np.testing.assert_array_equal(protected_delta(self.w, self.c, self.c), np.zeros_like(self.w))

    def test_gradient_convergence_on_projection_examples(self):
        for mode in ("shear", "erased_feature"):
            row = outcomes(4, mode)
            np.testing.assert_allclose(row["gd_128"], row["protected_fp64"], atol=1e-10)
        # Both solvers use the same data and target. This test compares weights.
        expected = protected_delta(self.w, self.x[0], self.c, precision="reference")
        trained = dict(gradient_baselines(self.w, self.x[0], self.c))["gd_128"]
        np.testing.assert_allclose(expected, trained, atol=1e-9)

    def test_reject_bad_inputs(self):
        for bad in (self.x[0, :-1], self.x[0, :, :-1], np.zeros_like(self.x),
                    self.x * np.nan, self.x[:0]):
            with self.assertRaises(ValueError):
                protected_delta(self.w, bad, self.c)
        with self.assertRaises(ValueError):
            protected_delta(self.w, self.x, self.c, protection=-1)


if __name__ == "__main__":
    unittest.main()
