"""Exercise strict interval semantics, invalid histories and action timing."""
import tempfile
import unittest

import numpy as np

from .native_interval import IntervalCore, Interval, U
from .check_hia_interval import branches, native_sequence


class TestIntervals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.core = IntervalCore(tmp.name)

    def test_tie_and_recovery(self):
        # First two outcomes tie. Next two favor the shadow even while it is rejected.
        y = [1, 0, 1, 1, 0]
        rows = np.tile(np.array([0, 0, U]), (len(y), 1))
        flags, values = native_sequence(self.core, rows, np.zeros((len(y), 2)), np.zeros(len(y)), y)
        self.assertEqual(flags.tolist(), [True, True, False, False, True])
        self.assertEqual(values["gated"].tolist(), [1., 1., 0., 0., 1.])
        self.assertTrue(values["always"].all())

    def test_hold_row_not_features(self):
        rows = np.array([[U, 0, 0], [0, 0, 0], [0, U, 0], [0, 0, U]])
        pair = np.array([[.25, 0.], [.75, 0.], [0., .5], [0., .125]])
        flags, values = native_sequence(self.core, rows, pair, np.zeros(4), [1, 1, 0, 0])
        self.assertEqual(values["always"].tolist(), [.25, .75, .5, .125])
        self.assertTrue(flags.all())

    def test_boundaries_and_clipping(self):
        for sign in (-1., 1.):
            rows = np.tile(np.array([U, 0, 0]), (120, 1))
            pair = np.full((120, 2), sign*4)
            y = [int(sign < 0)]*120
            flags, data = native_sequence(self.core, rows, pair, np.asarray(y, float), y)
            self.assertEqual(int(flags.sum()), 2)
            self.assertTrue(np.all(data["always"] == float(sign > 0)))

    def test_one_integer_unit(self):
        # One Q60 unit is decisive. An exact tie must switch to the parent.
        row = np.array([0, 0, 0])
        zero = np.zeros(2)
        gate = Interval(self.core)
        gate.issue(row, zero, 1/U)
        gate.feedback(0)
        gate.issue(row, zero, 0.)
        gate.feedback(0)
        self.assertTrue(gate.issue(row, zero, 0.)[0])
        gate.feedback(0)
        gate.issue(row, zero, 0.)
        gate.feedback(0)
        self.assertFalse(gate.issue(row, zero, 0.)[0])

    def test_call_order_and_domain(self):
        gate = Interval(self.core)
        row = np.array([0, 0, U])
        pair = np.zeros(2)
        with self.assertRaises(ValueError):
            gate.feedback(1)
        for invalid in ((row, pair, np.nan), (row, pair, -1.), (row, pair+np.inf, 1.),
                        (row, pair+4.01, 0.), (row[:2], pair, 0.), (row.astype(float), pair, .2),
                        (np.array([U, U, 0]), pair, 0.), (row-1, pair, .5)):
            with self.assertRaises(ValueError):
                gate.issue(*invalid)
        gate.issue(row, pair, 0.)
        with self.assertRaises(ValueError):
            gate.issue(row, pair, 1.)
        with self.assertRaises(ValueError):
            gate.feedback(2)
        gate.feedback(0)
        for _ in range(119):
            gate.issue(row, pair, 1.)
            gate.feedback(1)
        with self.assertRaises(ValueError):
            gate.issue(row, pair, 1.)

    def test_all_feedback_cuts(self):
        rng = np.random.default_rng(127)
        rows = rng.integers(0, U//2, (31, 3))
        pair = rng.uniform(-1., 1., (31, 2))
        parent = rng.random(31)
        y = rng.integers(0, 2, 31).tolist()
        original, scores = native_sequence(self.core, rows, pair, parent, y)
        for t in range(len(y)):
            altered = y[:t]+[1-z for z in y[t:]]
            flags, values = native_sequence(self.core, rows, pair, parent, altered)
            np.testing.assert_array_equal(original[:t+1], flags[:t+1])
            np.testing.assert_array_equal(scores["gated"][:t+1], values["gated"][:t+1])
        direct, margins = branches(y, scores["parent"], scores["always"], True)
        np.testing.assert_array_equal(original, direct)
        self.assertEqual(len(margins), 15)
