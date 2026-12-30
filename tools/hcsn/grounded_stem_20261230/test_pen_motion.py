"""CPU-only checks for the command, geometric decoder and classifier interface."""
import math
import unittest

import numpy as np

from . import pen_motion as motion
from .pen_motion_reader import normalize


class PenMotion(unittest.TestCase):
    C = motion.Motion(92.25, 0.17, 97.5, (13.5, 6), -0.07)

    def test_domain(self):
        for digit in (True, -1, 10, "5", 0.0):
            with self.assertRaises(ValueError):
                motion.Writer(digit, self.C)
        for bad in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                motion.Motion(1, 0, bad, (0, 0), 0)
        w = motion.Writer(0, self.C)
        w.sample(0.3 * w.seconds)
        for bad in (-1, 0, w.seconds + 1, float("nan")):
            with self.assertRaises(ValueError):
                w.sample(bad)
        w.sample(w.seconds)

    def test_all_strokes_and_endpoints(self):
        for i in range(10):
            points = np.asarray(motion.POINTS[i])
            p, slopes = motion.geometry(points, 0.)
            np.testing.assert_allclose(motion.cubic(p, slopes, np.arange(len(p))), points, atol=1e-15)
            c = motion.Motion(2, 0., 3, (3, 2), 0.)
            ts, xy, pars = motion.render(i, c, 57)
            np.testing.assert_array_equal(xy[0], c.start)
            np.testing.assert_allclose(xy[-1] - c.start, 2 * (p[-1] - p[0]), atol=2e-15)
            self.assertTrue(np.all(np.diff(ts) > 0) and np.all(np.diff(pars) > 0))

    def test_velocity_covariance(self):
        # Same path under a rotation, speed change, scale and translation.
        c = motion.Motion(1, 0, 1, (0, 0), self.C.bend)
        t0, xy0, _ = motion.render(6, c, 65)
        t1, xy1, _ = motion.render(6, self.C, 65)
        z = xy0[:, 0] + 1j * xy0[:, 1]
        a = self.C.angle
        z *= self.C.size * complex(math.cos(a), math.sin(a))
        np.testing.assert_allclose(t1, t0 * self.C.size / self.C.speed, atol=1e-13, rtol=0)
        np.testing.assert_allclose(xy1 - self.C.start, np.c_[z.real, z.imag], atol=1e-12, rtol=0)

    def test_live_memory_and_ablations(self):
        for mode in ("missing", "passive", "reset"):
            with self.assertRaises(motion.Silent):
                motion.render(6, self.C, 41, mode)
        for index in (1, 7):
            w = motion.Writer(1, self.C)
            w.sample(0)
            # Erasure or a second live gate must block the next coordinate.
            w.state[index] = float(index != 1)
            with self.assertRaises(motion.Silent):
                w.sample(0.1 * w.seconds)

    def test_interleaving(self):
        writers = [motion.Writer(i, self.C) for i in (8, 2)]
        records = [motion.render(i, self.C, 19, "direct") for i in (8, 2)]
        for j in range(19):
            for writer, (times, xy, _) in zip(writers, records):
                observed, _ = writer.sample(times[j])
                np.testing.assert_array_equal(observed, xy[j])

    def test_packet_does_not_retain_translation_or_size(self):
        xy = np.c_[np.arange(8), np.arange(8)**2]
        self.assertEqual(len(normalize(xy)), 16)
        self.assertEqual(normalize(xy), normalize(2.25 * xy + (14.5, -34.25)))
        with self.assertRaises(ValueError):
            normalize(np.ones((8, 2)))


if __name__ == "__main__":
    unittest.main()
