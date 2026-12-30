"""Contract checks for the new analog state. Run as a package module."""
from fractions import Fraction as Q
import math
import unittest

from . import refresh as f


class RefreshTests(unittest.TestCase):
    def test_analytic_envelope(self):
        # p'(x) as a quadratic in s=x^2. Its vertex lies between our intervals.
        def slope(s):
            return 5 * s * s - Q(15, 4) * s + Q(1, 4)

        limits = [slope(x * x) for x in (Q(0), Q(1, 10), Q(9, 10), Q(11, 10))]
        for k in limits:
            for beta in (Q(22, 100), Q(633, 1000)):
                self.assertLess(abs(1 - k * beta), Q(954, 1000))
        self.assertLess(Q(954, 1000) / 10 + Q(4, 1000), Q(1, 10))

    def test_boundary_states(self):
        for center in (-1, 0, 1):
            for offset in (-0.1, 0, 0.1):
                for dt in (0.05, 0.125, 0.2):
                    for cue in (-1, -0.25, 0, 0.25, 1):
                        if center * cue < 0:
                            with self.assertRaises(f.Conflict):
                                f.step(center + offset, cue, dt)
                            continue
                        z = f.step(center + offset, cue, dt)
                        target = center if cue == 0 else int(math.copysign(1, cue))
                        for err in (-0.004, 0.004):
                            self.assertEqual(f.read(z + err), target)

    def test_faults(self):
        state = f.step(f.reset(), -0.25)
        for cue, dt in ((1, 0.2), (-1, 0), (-0.125, 0.1), (False, 0.2), (0, 0.5)):
            with self.assertRaises(ValueError):
                f.step(state, cue, dt)
        self.assertEqual(f.read(state), -1)
        self.assertEqual(f.read(f.step(f.reset(), 1)), 1)
        with self.assertRaises(ValueError):
            f.read(f.transition(state, 0.0, 0.2, feedback=False))


if __name__ == "__main__":
    unittest.main()
