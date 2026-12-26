"""Synthetic capacity, blinded-input, aggregation and wire tests."""
import unittest

import numpy as np

from ..links import Moments
from .clusters import (D, REG, balanced, cocluster, diagnostics, distances,
                       embed, finish, group_sums, head, local_factors)
from .fit import stages
from .scoring import compare
from .wire import traffic


class TestClustering(unittest.TestCase):
    def test_assignment(self):
        x = np.repeat(np.eye(4), 4, axis=0)
        members, costs = balanced(x, 4)
        self.assertEqual(costs[-1], 0)
        np.testing.assert_array_equal(np.sort(members.ravel()), np.arange(16))
        np.testing.assert_array_equal(members // 4, np.repeat(members[:, :1] // 4, 4, axis=1))
        self.assertEqual(cocluster(members, members[::-1, ::-1]), 1)
        self.assertEqual(cocluster(members, members.T), 0)
        audit = diagnostics(members, np.array([0, 2, 2, 2]), np.repeat(np.arange(4), 4))
        self.assertEqual(audit["pairs"], 1)
        self.assertEqual(audit["shared_receivers"], 3)
        tied, _ = balanced(np.zeros_like(x), 4)
        np.testing.assert_array_equal(np.sort(tied.ravel()), np.arange(16))
        with self.assertRaises(ValueError):
            balanced(x, 5)

    def test_embedding_never_reads_covariance(self):
        rng = np.random.default_rng(88)
        z = rng.normal(size=(24, 640))
        r = rng.normal(size=(12, 640))
        a, b = embed(z, r)
        z[:, 320:], r[:, 320:] = np.nan, np.nan
        x, y = embed(z, r)
        np.testing.assert_array_equal(x, a)
        np.testing.assert_array_equal(y, b)
        np.testing.assert_allclose(distances(x, y), ((x[:, None] - y)**2).sum(axis=-1), atol=1e-12)

    def test_proximal_normal_equation(self):
        rng = np.random.default_rng(89)
        x = rng.normal(size=(10, D))
        gram = x.T @ x
        rhs, parent = rng.normal(size=(2, D))
        beta = head(gram, rhs, REG, parent)
        np.testing.assert_allclose(gram @ beta - rhs, REG*(parent-beta), atol=1e-11)
        local = finish(local_factors(gram[None]), rhs[None], parent[None, None])
        np.testing.assert_allclose(local[0, 0], beta, atol=1e-11)
        np.testing.assert_array_equal(head(np.zeros_like(gram), 0*rhs, REG, parent), parent)

    def test_distributed_reconstruction(self):
        rng = np.random.default_rng(721)
        def sample(n):
            return Moments(np.broadcast_to(np.eye(D), (n, D, D)),
                           rng.normal(size=(n, D)), rng.normal(size=(n, 640)))
        own, a, b = sample(2), sample(104), sample(104)
        random = rng.permutation(104).reshape(26, 4)
        z = stages(own, local_factors(own.gram), a, b, random, rng.permutation(26))
        self.assertLess(z[6], 1e-11)
        g, rhs = group_sums(b.gram, b.rhs, z[1])
        np.testing.assert_allclose(g.sum(axis=0), b.gram.sum(axis=0))
        np.testing.assert_allclose(rhs.sum(axis=0), b.rhs.sum(axis=0), atol=1e-12)

    def test_wire_and_contrast(self):
        for n in (8, 14, 26, 48):
            cost = traffic(n)
            self.assertEqual(cost["distributed"] - cost["central"], 26*8*D)
            self.assertLess(cost["distributed_root"], cost["central"])
        counts = np.ones((12, 8))
        delta = np.ones((32, 2, 8))*.003
        self.assertTrue(compare(delta, counts)["passed"])
        delta[..., :4] = 0
        self.assertFalse(compare(delta, counts)["passed"])
