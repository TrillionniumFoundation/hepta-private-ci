"""Independent synthetic checks on the small and overloaded controls."""
from unittest import TestCase

from . import experiment as e
import numpy as np


class Tests(TestCase):
    def test_prefix_and_separation(self):
        for i in range(e.REPEATS):
            first = e.synthetic(e.TASK, i)
            for d in e.WIDTHS:
                np.testing.assert_array_equal(e.synthetic(2*(d-e.P), i)[:e.TASK], first)
            self.assertFalse(np.array_equal(first, e.synthetic(e.TASK, i+1)))

    def test_all_values(self):
        codes = np.arange(7**4, dtype=np.uint16)
        np.testing.assert_array_equal(e.pack(e.unpack(codes)), codes)
        with self.assertRaises(ValueError):
            e.pack(np.array([[7, 1, 2, 3]], dtype=np.uint8))
        with self.assertRaises(ValueError):
            e.unpack(np.array([7**4], dtype=np.uint16))

    def test_page_overflow(self):
        q = 1024-e.P
        with self.assertRaises(RuntimeError):
            e.pages(e.synthetic(q+1, 0), 1024, 1, e.P)
        self.assertEqual(e.pages(e.synthetic(q, 0), q, 4, 0)["capacity"], q)

    def test_colliding_extra_write(self):
        # A single legal dense key can destroy every old four-lane value.
        for d in e.WIDTHS:
            q = d-e.P
            state = np.full((4, q), .4, dtype=np.float32)
            key = np.full(q, 1/np.sqrt(q), dtype=np.float32)
            err = e.update(state, key, np.full(4, -.4, np.float32), q*float(key[0])**2)
            self.assertLess(err, .0001)
            recovered, protected, _ = e.serialize(state, e.P)
            self.assertFalse((e.decode(recovered) == 6).any())
            self.assertLess(protected, 1.e-5)

    def test_immediate_update_and_interference(self):
        state = np.zeros((4, 2), np.float32)
        e.update(state, np.array([1, 0], np.float32), np.ones(4, np.float32), 1.)
        e.update(state, np.array([1, 1], np.float32), -np.ones(4, np.float32), 2.)
        np.testing.assert_array_equal(state[:, 0], np.zeros(4))
        np.testing.assert_array_equal(state.sum(1), -np.ones(4))

    def test_joint_solutions_match_small_svd(self):
        keys = e.random_keys(60, 5, 20)
        y = e.LEVELS[e.synthetic(40, 3)]
        under = e.joint_under(keys[:8], y[:8])
        over = e.joint_over(keys, y)
        for a, b, solution in [(keys[:8], y[:8], under), (np.vstack((np.eye(20), keys)), y, over)]:
            fit = np.linalg.lstsq(a.astype(float), b.astype(float), rcond=None)[0]
            np.testing.assert_allclose(solution.T, fit, atol=1.e-6)
        with self.assertRaises(np.linalg.LinAlgError):
            e.joint_under(np.array([[1., 0.], [1., 0.]], np.float32), y[:2])
