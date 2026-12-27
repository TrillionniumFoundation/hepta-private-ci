from contextlib import ExitStack
import shutil
import unittest

import numpy as np

from .. import algebra
from . import triangular as t


@unittest.skipUnless(shutil.which("cc"), "requires a C compiler")
class RankRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.fn = stack.enter_context(t.kernel())

    def setUp(self):
        rng = np.random.default_rng(347)
        self.x, self.y = rng.normal(size=(29, 7)), rng.normal(size=(29, 4))
        self.g, self.c = algebra.moments(self.x, self.y, 1.)
        self.head = t.solve(self.g, self.c)

    def test_reference_lstsq_and_all_paths(self):
        for count in (1, 3, 4, 11, 29):
            with self.subTest(rows=count):
                u, v = self.x[:count], self.y[:count]
                design = np.vstack((self.x[count:], np.eye(7)))
                labels = np.vstack((self.y[count:], np.zeros((7, 4))))
                ref = np.linalg.lstsq(design, labels, rcond=None)[0]
                for state in (t.edit(self.fn, self.head, u, v),
                              t.reassemble(self.head, u, v),
                              t.onsite(self.g, self.c, u, v),
                              t.subtract(self.g, self.c, algebra.moments(u, v)),
                              t.once(self.head, u, v)):
                    np.testing.assert_allclose(state.w, ref, atol=1e-12)
                    if state.r is not None:
                        np.testing.assert_array_equal(np.triu(state.r), state.r)
                        np.testing.assert_allclose(state.r.T @ state.r, design.T @ design,
                                                   atol=1e-12)

    def test_roundtrip_noncontiguous_blocks(self):
        u, v = self.x[::2], self.y[::2]
        weights, factor, original = self.head.w.copy(), self.head.r.copy(), u.copy()
        h = self.head
        for _ in range(20):
            h = t.edit(self.fn, t.edit(self.fn, h, u, v), u, v, 1)
        np.testing.assert_array_equal(original, u)
        np.testing.assert_array_equal(factor, self.head.r)
        np.testing.assert_array_equal(weights, self.head.w)
        np.testing.assert_allclose(h.w, weights, atol=1e-12, rtol=0.)
        np.testing.assert_allclose(h.r, factor, atol=1e-12, rtol=0.)

    def test_failure_preserves_head(self):
        old = self.head.r.copy()
        with self.assertRaises(np.linalg.LinAlgError):
            t.edit(self.fn, self.head, self.x*100., self.y)
        np.testing.assert_array_equal(self.head.r, old)
        once = t.once(self.head, self.x[:2], self.y[:2])
        self.assertIsNone(once.r)
        with self.assertRaises(ValueError):
            t.edit(self.fn, once, self.x[:1], self.y[:1])

    def test_foreign_buffers_rejected_before_kernel(self):
        for u, v in ((self.x[:, :2], self.y), (self.x, self.y[1:]),
                     (self.x.astype(np.float32), self.y), (self.x, self.y[:, :1]),
                     (self.x[:0], self.y[:0]), (self.x[0], self.y)):
            with self.assertRaises(ValueError):
                t.edit(None, self.head, u, v)
        for diag in (0., -1., np.inf, np.nan):
            with self.assertRaises(ValueError):
                t.Head(np.diag([diag]), np.ones((1, 1)))

    def test_repeated_and_zero_rows(self):
        u = np.array([[2., 2., 0.], [0., 0., 0.], [2., 2., 0.]])
        v = np.ones((3, 1))
        head = t.solve(*algebra.moments(u, v, 1.))
        result = t.edit(self.fn, head, u, v)
        np.testing.assert_allclose(result.r, np.eye(3), atol=1e-13)
        np.testing.assert_allclose(result.w, 0., atol=1e-13)
