import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from . import projection as p


def data():
    rng = np.random.default_rng(567)
    x = h.augment(rng.normal(size=(90, 96)))
    return x, np.eye(10)[np.arange(90)%10]


class SupervisedCodes(unittest.TestCase):
    def test_global_local_and_balanced(self):
        x, y = data()
        labels = y.argmax(axis=1)
        sign, sizes = p.codes(x, y, 11)
        self.assertEqual(sign.shape, (90, 48))
        np.testing.assert_array_equal(sign[:, :10], 2.*y-1.)
        self.assertEqual(len(sizes), 30)
        self.assertEqual(sum(sizes), len(y))
        self.assertGreater(min(sizes), 0)
        local = sign[:, 10:40].reshape(-1, 10, 3)
        own = local[np.arange(len(labels)), labels]
        np.testing.assert_array_equal((own == 1.).sum(axis=1), 1)
        np.testing.assert_array_equal((own == 0.).sum(axis=1), 2)
        np.testing.assert_array_equal(local[y == 0.], -1.)
        codes = sign[:10, 40:]
        np.testing.assert_array_equal(codes.sum(axis=0), 0.)
        np.testing.assert_array_equal(sign[:, 40:], codes[labels])
        self.assertEqual(len(np.unique(codes.T, axis=0)), 8)
        np.testing.assert_array_equal(sign, p.codes(x, y, 11)[0])
        self.assertFalse(np.array_equal(sign, p.codes(x, y, 29)[0]))

    def test_degenerate_and_invalid_inputs(self):
        member = p.spheres(np.zeros((3, 9)), np.random.default_rng(5))
        np.testing.assert_array_equal(np.bincount(member), [1, 1, 1])
        with self.assertRaises(ValueError):
            p.spheres(np.ones((2, 9)), np.random.default_rng(5))
        x, y = data()
        y[1] = 0.
        with self.assertRaises(ValueError):
            p.codes(x, y, 9)

    def test_projection_identity_on_unconstrained_entries(self):
        sign = np.array([[1., 1., -1., -1., 0., 0.]])
        scores = np.array([[3., .5, 0., -4., 2., -3.]])
        target = np.clip(scores, *p.bounds(sign))
        np.testing.assert_array_equal(target, [[3., 1., -1., -4., 2., -3.]])
        np.testing.assert_allclose((scores-target)**2,
                                   np.where(sign == 0., 0., np.maximum(0., 1.-sign*scores)**2))

    def test_training_only_selection_and_no_backprop(self):
        x, y = data()
        with (patch.object(h, "gradients", side_effect=AssertionError("gradient")),
              patch.object(h, "adam", side_effect=AssertionError("adam"))):
            (b, w), info = p.train(x, y, 29)
        self.assertEqual((b.shape, w.shape), ((97, 48), (49, 10)))
        self.assertEqual(len(info["profile"]), 49)
        self.assertTrue(np.all(np.diff(info["profile"]) <= 1e-11))
        self.assertEqual(len(info["candidates"]), 12)
        best = min(range(12), key=lambda i: info["candidates"][i]["loss"])
        self.assertEqual(best, info["selected"])
        z = h.hidden(x, b)
        np.testing.assert_allclose((z.T @ z+np.eye(49)) @ w, z.T @ y, atol=1e-10)
        self.assertAlmostEqual(info["candidates"][best]["loss"], h.loss(z, y, b, w))
