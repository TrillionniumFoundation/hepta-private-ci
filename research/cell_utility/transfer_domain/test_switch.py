import itertools
import unittest

import numpy as np

from .switch import audit_paths, best, panel, route


class SparseSelection(unittest.TestCase):
    def test_prefix_and_share(self):
        seq = np.eye(5)
        other = seq.copy()
        other[2:] = 1
        hats = route(seq)
        np.testing.assert_array_equal(hats[:3], route(other)[:3])
        self.assertFalse(np.array_equal(hats[3],route(other)[3]))
        np.testing.assert_allclose(hats.sum(axis=1),1)
        self.assertGreater(hats.min(),0)

    def test_exact_paths(self):
        rng = np.random.default_rng(7)
        for _ in range(20):
            loss = rng.random((5,3))
            actual = [np.inf]*3
            for seq in itertools.product(range(3),repeat=5):
                j = sum(x!=y for x,y in zip(seq,seq[1:]))
                if j <= 2:
                    actual[j] = min(actual[j],loss[np.arange(5),seq].sum())
            np.testing.assert_allclose(best(loss),actual)
            panel(loss)

    def test_budget(self):
        for chance,calls in ((0,1),(1,3)):
            a = audit_paths(np.ones((4,3)),np.arange(1,5),chance)
            self.assertEqual(a["accuracy"]["mean"],0)
            self.assertEqual(a["calls_per_step"]["mean"],calls)
