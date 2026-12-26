import os
from types import SimpleNamespace
import unittest

import numpy as np

from tiny_story import Network, Tokens
import projection as pr
from projection_passages import PROTECT, TRANSFER


class Projection(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(4)
        s = self.rng.normal
        self.raw_h, self.raw_x = s(size=(20, 6)), s(size=(20, 10))
        self.a = pr.Batch.raw(self.raw_x, self.raw_h, np.arange(20) % 4)
        self.u, self.z = s(size=(4, 6)), s(size=(16, 10))

    def test_forward_normalization(self):
        d = self.rng.normal(size=(10, 6))
        r = self.raw_h + self.raw_x @ d
        np.testing.assert_allclose(self.a.logits(d, self.u), r/pr.rms(r) @ self.u.T, atol=1e-12)

    def test_minimum_target(self):
        a, u = self.a, self.u
        t = pr.targets(a, u)
        scores = (a.h+t) @ u.T - 2*np.eye(4)[a.y]
        np.testing.assert_allclose(scores-scores[:, :1], 0, atol=1e-12)
        c = u[:-1]-u[-1]
        np.testing.assert_allclose(t @ (np.eye(6)-np.linalg.pinv(c)@c), 0, atol=1e-12)
        one = a.select([0])
        np.testing.assert_allclose(one.x @ pr.outer(one, u), t[:1], atol=1e-12)

    def test_augmented_least_squares(self):
        a, u, z = self.a, self.u, self.z
        for p, reg in pr.GRIDS["direct"]:
            s = np.mean(a.x**2)
            stacked = np.vstack([a.x/np.sqrt(len(a.x)), z*np.sqrt(p/len(z)), np.eye(10)*np.sqrt(reg*s)])
            right = np.vstack([pr.targets(a, u)/np.sqrt(len(a.x)), np.zeros((26, 6))])
            expected = np.linalg.lstsq(stacked, right, rcond=None)[0]
            np.testing.assert_allclose(pr.direct(a, u, z, p, reg), expected, atol=1e-12)

    def test_gradient(self):
        for p in (0, 1):
            d = self.rng.normal(scale=.05, size=(10, 6))
            f = lambda b: pr.backward(self.a, self.u, self.z, b, p)
            grad = f(d)[1]
            for j in range(d.size):
                e = np.zeros_like(d)
                e.flat[j] = 1.e-5
                self.assertAlmostEqual(grad.flat[j], (f(d+e)[0]-f(d-e)[0])/2.e-5, places=7)

    def test_preservation(self):
        zero = np.zeros((10, 6))
        m = pr.movement(self.a, self.u, zero)
        self.assertEqual((m["changed"], m["kl"], m["nll_delta"]), (0, 0, 0))
        self.assertEqual((len(PROTECT), len(TRANSFER), len(set(PROTECT+TRANSFER))), (8, 8, 16))

    @unittest.skipUnless(os.getenv("TINY"), "requires pinned public inputs")
    def test_model_projection(self):
        m, t = Network(os.environ["TINY"]), Tokens(os.environ["TINY"])
        enc = pr.ActionEncoder(m, t, "retail", 16)
        rows = [SimpleNamespace(x=tuple(int(i == j) for j in range(64)), y=i % 16)
                for i in range(64)]
        self.assertEqual(len(set(tuple(enc.prompt(r.x)) for r in rows)), 64)
        self.assertRaises(ValueError, enc.prompt, [0]*63)
        self.assertRaises(ValueError, enc.prompt, [0]*63+[2])
        a = enc.batch(rows)
        self.assertEqual(len(set(enc.labels)), 16)
        z = pr.language(m, t, PROTECT).x
        d = pr.direct(a, enc.u, z, 1, .03)
        expected = m.logits(m.forward(enc.prompt(rows[1].x), d)[1])[-1]
        np.testing.assert_allclose(a.logits(d, m.unembed)[1], expected, atol=1e-11)
        for p in [0, 1]:
            f = lambda b: pr.backward(a, enc.u, z, b, p)
            g = f(d)[1]
            for _ in range(12):
                e = self.rng.normal(size=d.shape)
                e /= np.linalg.norm(e)
                self.assertAlmostEqual(np.vdot(e, g), (f(d+1.e-5*e)[0]-f(d-1.e-5*e)[0])/2.e-5,
                                       places=7)
        delta = pr.bp(a, enc.u, z, 1, .0003, 8)
        self.assertLess(f(delta)[0], f(np.zeros_like(delta))[0])
