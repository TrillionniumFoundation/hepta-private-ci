"""Checks for changed-field placement and C1 branch behavior."""

import unittest

import numpy as np

from guarded_clock import BoundedClock, GuardedClock, smoothstep
from proof import derive


class GuardedClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = GuardedClock()
        cls.original = BoundedClock()
        cls.theta = np.array([.2, .7, .0004])

    def test_guard_is_inward_and_inactive_in_center(self):
        self.assertGreater(self.model.guard(np.array(-.95)), 7.999999999999)
        self.assertLess(self.model.guard(np.array(.25)), -7.999999999999)
        np.testing.assert_array_equal(self.model.guard(np.array([-.8, -.5, 0., .1])), np.zeros(4))

    def test_smoothstep_glue_has_zero_first_derivative(self):
        values = np.array([0., 1.], dtype=complex) + 1j * 1e-28
        np.testing.assert_array_equal(smoothstep(values).imag, np.zeros(2))
        for value in [0., 1.]:
            for delta in [-1e-7, 1e-7]:
                derivative = smoothstep(np.array(value + delta + 1j * 1e-28)).imag / 1e-28
                self.assertLess(abs(derivative), 1e-6)

    def test_guard_changes_only_absolute_force_before_clock(self):
        state = self.model.initial(self.theta, relative=[-.925, .3, -.2, .225, .5, .2])
        difference = self.model.rhs(state, self.theta) - self.original.rhs(state, self.theta)
        expected = np.zeros(6)
        expected[0::3] = self.model.coordinate_rate * self.model.guard(self.model.margin(state[0::3]))
        np.testing.assert_allclose(difference, expected, rtol=2e-15, atol=2e-15)
        np.testing.assert_array_equal(difference[[1, 2, 4, 5]], np.zeros(4))
        absolute = self.model.absolute(state, self.theta)
        difference_raw = self.model.rhs(absolute, self.theta, False) - self.original.rhs(absolute, self.theta, False)
        expected[0::3] /= self.model.coordinate_rate
        np.testing.assert_allclose(difference_raw, expected, rtol=2e-14, atol=2e-14)

    def test_outside_certified_initials_are_rejected(self):
        with self.assertRaises(ValueError):
            self.model.initial(self.theta, relative=[-.99, 0., 0., 0., 0., 0.])
        with self.assertRaises(ValueError):
            self.model.initial(self.theta, relative=[0., 2., 0., 0., 0., 0.])

    def test_exact_bound_checks_and_source_identities(self):
        self.assertEqual(derive()["status"], "pass")


if __name__ == "__main__":
    unittest.main()
