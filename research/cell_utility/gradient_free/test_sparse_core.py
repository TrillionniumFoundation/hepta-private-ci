import unittest

import numpy as np
from scipy import sparse

import hybrid as h
from . import sparse_core as sc


class SparseTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(411)
        self.terms = sparse.csr_matrix(rng.normal(size=(120, 17))*(rng.random((120, 17)) > .6))
        self.labels = np.arange(120) % 10

    def test_means_and_diagonal_equal_respective_primal_systems(self):
        x, labels = self.terms, self.labels
        stats = sc.Stats.build(x, labels, squared=True)
        means = sc.augmented(stats.sums).toarray()
        means[:, :-1] /= stats.counts[:, None]
        centered = sc.augmented(x).toarray()-means[labels]
        for method in ("means", "diagonal"):
            head = sc.Head(stats, method)
            gram = means.T @ (stats.counts[:, None]*means)+np.eye(means.shape[1])
            if method == "diagonal":
                gram += np.diag(np.sum(centered**2, axis=0))
            weights = np.linalg.solve(gram, means.T * stats.counts)
            expected = sc.augmented(x) @ weights
            np.testing.assert_allclose(head.predict(x), expected, atol=1e-12)
            loss = (np.sum((expected-np.eye(10)[labels])**2)+np.sum(weights**2))/(2*len(labels))
            self.assertAlmostEqual(loss, sc.objective(x, labels, head))

    def test_means_and_diagonal_are_exact_if_each_class_constant(self):
        y = self.labels
        x = self.terms[y]
        z = h.augment(x.toarray())
        predicted = z @ h.readout(z, np.eye(10)[y])
        stats = sc.Stats.build(x, y, True)
        for m in ("means", "diagonal"):
            np.testing.assert_allclose(sc.Head(stats, m).predict(x), predicted, atol=1e-11)

    def test_delete_group_and_reject_replay(self):
        for m in sc.METHODS:
            parts = sc.Ledger(m)
            first = self.labels < 6
            parts.add(0, self.terms[first], self.labels[first])
            before = sc.Head(parts.merged(), m)
            parts.add(1, self.terms[~first], self.labels[~first])
            after = sc.Head(parts.merged(), m)
            if m == "cosine":
                np.testing.assert_allclose(before.predict(self.terms), after.predict(self.terms)[:, :6])
            parts.remove(1)
            self.assertLess(before.distance(sc.Head(parts.merged(), m)), 1e-14)
            with self.assertRaises(ValueError):
                parts.remove(1)
            with self.assertRaises(ValueError):
                parts.add(1, self.terms[~first], self.labels[~first])

    def test_lsqr_dense_small_case(self):
        report = sc.linear_solve(self.terms, self.labels, (self.terms, self.labels), check_dense=True)
        self.assertLess(report["dense_check"]["max_score_error"], 1e-4)
        self.assertLess(report["normal_relative"], 1e-4)
        self.assertEqual(report["weights_bytes"], 18*10*8)

    def test_storage_extremes_and_uncompressed_lexicon(self):
        for count in (0, 10):
            x = sparse.csr_matrix(np.full((3, 10), count, dtype=float))
            self.assertAlmostEqual(sc.storage(x)["support_bits"], 0.)
        x = sparse.eye(8, format="csr")
        self.assertAlmostEqual(sc.storage(x)["support_bits"], 24.)
        v = sc.vectorizer(0)
        z = sc.features(v, ["word text", "other"], fit=True)
        self.assertEqual(z.shape[1], len(v.vocabulary_))
        np.testing.assert_allclose(z.multiply(z).sum(axis=1), np.full((2, 1), 96.))
