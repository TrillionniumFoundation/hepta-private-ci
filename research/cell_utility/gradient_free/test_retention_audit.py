import unittest

import numpy as np

import hybrid as h
from . import retention_audit as audit


class RetentionTests(unittest.TestCase):
    def test_loss_sources_recovery_and_tied_winner(self):
        old = np.array([[3., 1.], [3., 1.], [3., 1.], [3., 1.], [1., 1.]])
        drift = np.array([[.2, 0.], [-4., 0.], [0., 0.], [-3., 0.], [0., 0.]])
        new = np.array([[0.], [2.], [4.], [-1.], [0.]])
        truth = np.array([0, 0, 0, 1, 0])
        counts = audit.changes(old, new, truth, drift)
        self.assertEqual(counts["lost_old_order"], 1)
        self.assertEqual(counts["lost_new_winner"], 1)
        self.assertEqual(counts["recovered"], 1)
        self.assertEqual(counts["guaranteed"], 1)
        self.assertEqual(counts["false_guarantees"], 0)

    def test_agrees_on_old_labels_with_direct_refit(self):
        rng = np.random.default_rng(620)
        x = h.augment(rng.normal(size=(85, 11)))
        y = np.arange(85) % 8
        old, new = (x[y < 5], y[y < 5]), (x[y >= 5], y[y >= 5])
        counts = audit.compare(old, new, (x, y))
        self.assertLess(counts["max_error"], 1e-12)
        self.assertEqual(counts["rows"], int(np.sum(y < 5)))
        with self.assertRaises(ValueError):
            audit.compare(old, old, (x, y))
