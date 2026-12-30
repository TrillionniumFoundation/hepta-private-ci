"""Local numeric tests. No model artifacts or Cargo required."""
import json
import unittest

import numpy as np

from . import pen_motion_v2 as m
from . import pen_motion_v2_check as check


class MultiStroke(unittest.TestCase):
    c = m.Command(51, -.18, 68, 293, (19.5, -3.0), .054)

    def test_minimum_jerk_clock(self):
        for edge in (0., 1.):
            self.assertEqual(m.rate(edge), (edge, 0, 0))
        self.assertEqual(m.rate(.5), (.5, 1.875, 0.))
        for edge in (.5-1/np.sqrt(12), .5+1/np.sqrt(12)):
            self.assertAlmostEqual(abs(m.rate(edge)[2]), 10/np.sqrt(3))

    def test_unchanged_rows(self):
        before = m.Field(self.c, previous=True)
        after = m.Field(self.c)
        for digit in range(10):
            x = before.table[digit, :before.lengths[digit]]
            y = after.table[digit, :after.lengths[digit]]
            self.assertEqual(np.array_equal(x, y), digit not in (0, 5))

    def test_stroke_edges(self):
        t = m.render(5, m.Field(self.c), subdivisions=7)
        self.assertEqual(np.flatnonzero(t.down[1:] != t.down[:-1]).tolist(), [62, 69, 83])
        self.assertTrue(t.down[0] and not t.down[-1])
        self.assertGreater(np.linalg.norm(t.xy[70] - t.xy[63]), 0)
        np.testing.assert_array_equal(t.velocity[::7], 0)
        np.testing.assert_array_equal(t.acceleration[::7], 0)

    def test_ink_boundary_skips_air(self):
        xy = np.array([[0., 0.], [1., 0.], [50., 0.], [56., 0.]])
        trace = m.Trace(np.arange(4), xy, 0*xy, 0*xy, np.array([True, False, True, False]))
        np.testing.assert_array_equal(m.eight(trace)[:, 0], [0., 50., 51., 52., 53., 54., 55., 56.])
        trace.down[:] = False
        with self.assertRaises(ValueError):
            m.eight(trace)

    def test_time_and_event_contract(self):
        f = m.Field(self.c)
        for mode in ("missing", "passive"):
            with self.assertRaises(m.base.Silent):
                m.render(5, f, mode)
        w = m.Writer(5, f)
        w.sample(w.ends[1])
        for bad in (-1, 0., w.ends[-1]+1, float("nan")):
            with self.assertRaises(ValueError):
                w.sample(bad)
        w.state[4] = 1.
        with self.assertRaises(m.base.Silent):
            w.sample(w.ends[2])

    def test_independent_reference(self):
        f = m.Field(self.c)
        for digit in range(10):
            ref = check.reference(digit, self.c)
            trace = m.render(digit, f)
            metrics = check.compare(trace, ref, f, digit, "full")
            self.assertEqual(check.geometry([metrics])["joint"], 1)
        self.assertGreater(check.endpoints(f, 5, "cubic")[2], check.TOL)

    def test_numpy_conditions_serialize(self):
        c = check.commands(True)[0]
        f = m.Field(c)
        metrics = check.compare(m.render(5, f), check.reference(5, c), f, 5, "full")
        data = json.dumps(check.geometry([metrics]), allow_nan=False)
        self.assertEqual(json.loads(data)["joint"], 1)

    def test_bad_acceleration(self):
        for value in (-4., 0., np.inf, np.nan):
            with self.assertRaises(ValueError):
                m.Command(21, 0, 3, value, (0, 0), 0.)


if __name__ == "__main__":
    unittest.main()
