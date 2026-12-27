"""Synthetic checks for feature geometry and leakage boundaries."""
import unittest

import numpy as np

import hybrid as h
from . import calibrate as cal, kernel as k


class KernelTest(unittest.TestCase):
    def setUp(self):
        self.x = np.random.default_rng(21).normal(size=(96, 96))
        self.x[0] = 0.
        self.u = k.unit(self.x)
        self.scale = k.median_sq(self.u)

    def test_zero_and_intercept(self):
        x = h.augment(self.x)
        linear = k.Features("unit", 1, 1.)
        z = linear.transform(x)
        self.assertEqual(z.shape, x.shape)
        self.assertEqual(z[0, :-1].sum(), 0.)
        np.testing.assert_allclose(np.linalg.norm(z[1:, :-1], axis=1), 1.)
        x[1, -1] = 0.
        with self.assertRaises(ValueError):
            linear.transform(x)

    def test_groups_and_duplicates(self):
        self.assertEqual(k.dictionary(self.u, 12).shape, (12, 96))
        with self.assertRaises(ValueError):
            k.dictionary(self.u[:-1], 12)
        with self.assertRaises(ValueError):
            k.dictionary(self.u, 5)
        a = np.tile(self.u, (8, 1))
        a[:] = a[1]
        centers = k.dictionary(a, 96)
        features = k.Features("nys96", 1, 1., centers)
        z = features.transform(h.augment(a[:1]))
        self.assertAlmostEqual(float((z @ z.T)[0, 0]), 1+96/(96+k.JITTER), 9)

    def test_maps(self):
        for name in k.ARMS:
            m = k.basis(name)
            centers = np.resize(self.u, (m, k.D)) if "nys" in name else None
            f = k.Features(name, 11, self.scale, centers)
            z = f.transform(h.augment(self.x))
            self.assertEqual(z.shape, (96, k.width(name)+1))
            self.assertTrue((z[:, -1] == 1.).all())
            if name == "unit":
                continue
            if centers is not None:
                cross = k.gaussian(self.u, centers, self.scale)
                base = k.gaussian(centers, centers, self.scale)+k.JITTER*np.eye(m)
                target = cross @ np.linalg.solve(base, cross.T)
            else:
                a = self.u @ f.freq
                target = np.cos(a[:, None, :]-a[None, :, :]).mean(axis=2)
            if name.startswith("unit_"):
                target = (target+self.u @ self.u.T)/2
            np.testing.assert_allclose(z @ z.T, 1+target, atol=1e-9)

    def test_group_split(self):
        self.assertEqual(cal.validation("Hey, 21 Minutes"), cal.validation("5 MINUTES please"))
        self.assertEqual(k.task_weight("row", 8), 1.)
        self.assertEqual(k.task_weight("task", 100)*100, 336.9)
        self.assertEqual(sum(len(list(cal.configurations(n))) for n in k.ARMS), 152)

    def test_holdout_is_not_in_fit(self):
        x = np.repeat(np.eye(10), 3, axis=0)
        y = np.repeat(np.arange(10), 3)
        keep = np.arange(len(x)) % 3 == 0
        x[keep] *= -1e4
        scores = cal.evaluate(x, y, np.full(10, 3), keep)
        self.assertTrue(all(v == 0. for v in scores.values()))
        x[keep] *= -1
        scores = cal.evaluate(x, y, np.full(10, 3), keep)
        self.assertTrue(all(v == 1. for v in scores.values()))
