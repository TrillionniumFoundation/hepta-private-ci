"""Independent numerical and rejection checks for the finite-key compiler."""
import json
import unittest

import numpy as np

if __package__:
    from .protected import edit
else:
    from protected import edit


class ProtectedEditTests(unittest.TestCase):
    def test_joint_minimum_norm_oracle(self):
        rng = np.random.default_rng(3099)
        for keep_rows, edits, width in [(0, 4, 28), (9, 12, 35), (8, 3, 1024)]:
            with self.subTest(keep_rows=keep_rows):
                w = rng.normal(scale=.1, size=(4, width)).astype("f")
                h = rng.normal(size=(edits, width)).astype("f")
                k = rng.normal(size=(keep_rows, width)).astype("f")
                y = rng.normal(size=(edits, len(w))) + 2.25
                original = [a.copy() for a in (w, h, y, k)]
                new, stats = edit(w, h, y, k, max_norm=30)
                # Independent oracle solves all rows at once, no projection.
                a = np.vstack((h, k)).astype("d")
                b = np.vstack((y - h.astype("d") @ w.T, np.zeros((len(k), len(w)))))
                delta = np.linalg.lstsq(a, b, rcond=None)[0]
                np.testing.assert_allclose(new, w + delta.T, atol=2e-7, rtol=2e-7)
                self.assertEqual(stats["remaining_feature_dimensions"], width-edits-keep_rows)
                self.assertEqual(new.dtype, np.float32)
                self.assertFalse(np.shares_memory(w, new))
                for old, actual in zip(original, (w, h, y, k)):
                    np.testing.assert_array_equal(old, actual)
                json.dumps(stats, allow_nan=False)

    def test_duplicate_and_rescaled_constraints(self):
        w = np.zeros((2, 3), dtype="f")
        h = [[1, 1, 0], [2, 2, 0], [0, 0, 0]]
        k = [[1e-20, 0, 0], [3, 0, 0]]
        new, s = edit(w, h, [[2, 1], [4, 2], [0, 0]], k, max_norm=3)
        np.testing.assert_allclose(new, [[0, 2, 0], [0, 1, 0]], atol=1e-7)
        self.assertEqual((s["keep_rank"], s["projected_edit_rank"]), (1, 1))

    def test_full_rank_keep(self):
        w = np.array([[3., 1.]], dtype="f")
        h = [[1., 0.]]
        k = [[1., 1.], [1., 2.]]
        new, s = edit(w, h, [[3.]], k, max_norm=0)
        np.testing.assert_array_equal(new, w)
        self.assertIsNone(s["projected_smallest_kept"])
        with self.assertRaisesRegex(ValueError, "infeasible"):
            edit(w, h, [[0.]], k, max_norm=1e20)

    def test_infeasible_keeps_inputs(self):
        w = np.zeros((1, 2), dtype="f")
        h = np.array([[1, 2], [1, 2]], dtype="f")
        with self.assertRaisesRegex(ValueError, "infeasible"):
            edit(w, h, [[0], [1]], np.empty((0, 2)), max_norm=20)
        np.testing.assert_array_equal(w, np.zeros_like(w))

    def test_budget_after_rounding(self):
        with self.assertRaisesRegex(ValueError, "exceeds budget"):
            edit(np.zeros((1, 2), dtype="f"), [[1, 0]], [[.1]], [[0, 1]], max_norm=.1)

    def test_unrepresentable_update(self):
        # Mathematically feasible, but adding one to 2**25 is lost in FP32.
        w = np.array([[2**25, -(2**25)]], dtype="f")
        with self.assertRaisesRegex(ValueError, "float32 batch target"):
            edit(w, [[1, 1]], [[1]], [[0, 1]], max_norm=2.)

    def test_coordinate_transport(self):
        w = np.zeros((1, 3), dtype="f")
        h = np.array([[1., 0., 0.]])
        new, _ = edit(w, h, [[3.]], [[0., 0., 1.]], max_norm=4.)
        p = [1, 2, 0]
        self.assertGreater(float(np.max(abs(h[:, p] @ new.T - 3))), 1.)
        np.testing.assert_array_equal(h[:, p] @ new[:, p].T, [[3.]])

    def test_bad_inputs(self):
        w = np.zeros((1, 2), dtype="f")
        h, y, k = [[1, 2]], [[1]], [[0, 1]]
        for z in (-1., np.nan, np.inf, True, None):
            with self.assertRaises(ValueError):
                edit(w, h, y, k, max_norm=z)
        for args in [(w.astype("d"), h, y, k), (w, [[1e41, 0]], y, k),
                     (w, [[1j, 2]], y, k), (w, h, [[np.inf]], k),
                     (w, h, y, [[0, np.nan]]), (w, h, y, []), (w, h, [[1, 2]], k)]:
            with self.assertRaises(ValueError):
                edit(*args, max_norm=2.)


if __name__ == "__main__":
    unittest.main()
