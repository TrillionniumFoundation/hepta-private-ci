import unittest

import numpy as np
from scipy import sparse

import hybrid as h
from . import dual_gap


class GapTests(unittest.TestCase):
    def test_cross_term_for_inexact_reference(self):
        rng = np.random.default_rng(357)
        x = h.augment(rng.normal(size=(102, 17)))
        y = np.eye(4)[np.arange(len(x)) % 4]
        best = h.readout(x, y)
        ref = best+rng.normal(scale=.03, size=best.shape)
        other = best+rng.normal(scale=.05, size=best.shape)
        report = dual_gap.audit(sparse.csr_matrix(x), y, sparse.csr_matrix(x[:29]), ref, other)
        self.assertGreater(abs(report["cross_term"]), .001)
        self.assertLess(report["identity_error"], 1e-12)
        self.assertLess(np.linalg.norm(ref-best), report["ref_weight_bound"])
        self.assertEqual(report["wrong"], 0)

    def test_identity_at_tied_and_unique_predictions(self):
        x = np.eye(8)
        y = np.eye(4)[np.arange(8) % 4]
        w = y/2
        scores = sparse.csr_matrix(np.vstack((x, np.zeros((1, 8)))))
        adjusted = w.copy()
        adjusted[1, 0] = 2.
        out = dual_gap.audit(sparse.csr_matrix(x), y, scores, w, adjusted)
        self.assertEqual(out["changed"], 1)
        self.assertEqual(out["comparison_protected"], 7)
        self.assertEqual(out["ref_query_protected"], 8)
        self.assertAlmostEqual(out["train_term"], out["penalty_term"])
