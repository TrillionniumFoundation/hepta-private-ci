import unittest

import numpy as np
from scipy import sparse

from . import algebra as a, study


class Algebra(unittest.TestCase):
    def test_duplicated_rows_and_overdetermined_qr(self):
        rng = np.random.default_rng(87)
        x, y = rng.normal(size=(13, 6)), np.eye(4)[rng.integers(4, size=13)]
        ref = a.solve(*a.moments(sparse.csr_matrix(x), y, 1.))
        for rows in (2, 6, 15):
            with self.subTest(rows=rows):
                u = np.repeat(x[:1], rows, axis=0)
                v = np.eye(4)[rng.integers(2, size=rows)]
                gram, rhs = a.moments(np.vstack((x, u)), np.vstack((y, v)), 1.)
                before = a.solve(gram, rhs)
                reduced = a.qr_rows(u, v)
                self.assertEqual(len(reduced[0]), min(rows, 10))
                for item, expected in zip(a.moments(*reduced), a.moments(u, v), strict=True):
                    np.testing.assert_allclose(item, expected, atol=1e-12)
                for pair in ((u, v), reduced):
                    state = a.remove(before, *pair)
                    np.testing.assert_allclose(ref.weights, state.weights, atol=1e-12)
                    np.testing.assert_allclose(ref.inverse, state.inverse, atol=1e-12)

    def test_untouched_class_exact_condition(self):
        u, v = np.array([[1., 0.]]), np.array([[1., 0., 0.]])
        x, y = np.eye(2), np.eye(3)[[1, 2]]
        before = a.solve(*a.moments(np.vstack((x, u)), np.vstack((y, v)), 1.))
        after = a.remove(before, u, v)
        self.assertNotEqual(float((u @ before.weights)[0, 1]), 0.)
        self.assertEqual(float((u @ before.weights)[0, 2]), 0.)
        self.assertGreater(abs(after.weights[0, 1]-before.weights[0, 1]), .1)
        np.testing.assert_array_equal(after.weights[:, 2], before.weights[:, 2])
        impact = a.column_impact(before, after, u, v, np.array([True, False, False]))
        self.assertEqual(impact["other"]["changed"], 1)

    def test_invalid_block_and_indefinite_schur(self):
        before = a.solve(np.eye(3), np.ones((3, 2)))
        for u, v in ((np.zeros((2, 2)), np.ones((2, 2))),
                     (np.zeros((2, 3)), np.ones((1, 2))),
                     (np.zeros((0, 3)), np.ones((0, 2)))):
            with self.assertRaises(ValueError):
                a.remove(before, u, v)
        with self.assertRaises(np.linalg.LinAlgError):
            a.remove(before, np.ones((1, 3)), np.ones((1, 2)))

    def test_mask_is_train_ordered_and_covers_each_domain(self):
        labels = {"a": 4, "b": 4, "c": 1, "d": 1}
        rows = [("placeholder", key) for _ in range(13) for key in labels]
        mask = study.mask_source(labels, rows)
        selected = {key for (_, key), take in zip(rows, mask, strict=True) if take}
        self.assertEqual(sorted(labels[key] for key in selected), [1, 4])
        self.assertEqual(list(mask), [key in selected and i < 40 for i, (_, key) in enumerate(rows)])
        with self.assertRaises(ValueError):
            study.mask_source(labels, rows[:12])

    def test_frozen_vocabulary(self):
        mask = np.array([False, False, True])
        _, _, first = study.representation(["repeat", "repeat", "special"], mask, ["one"])
        _, _, next_one = study.representation(["repeat", "repeat", "other"], mask, ["two"])
        self.assertEqual(first, next_one)

    def test_benchmark_schedule(self):
        report = study.benchmark({"a": lambda: 0, "b": lambda: 1})
        self.assertEqual(list(map(sorted, report["orders"])), [["a", "b"]]*11)
        for name, times in report["samples_ms"].items():
            self.assertEqual(len(times), 11)
            self.assertEqual(report["summary_ms"][name], a.extrema(times))
