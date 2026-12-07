"""Exact replay of both competing kernels, including strided ordinary state."""
import unittest

import numpy as np

from native_clock import kernel
from operators import tridiagonal
from positive_taylor import apply_transition, polynomial_active


class NativeClockTests(unittest.TestCase):
    def test_both_kernels_match_original_arithmetic(self):
        rng = np.random.default_rng(880311)
        implementation = kernel()
        for batch in (1, 3, 256):
            state = rng.random((batch, 8, 34))
            active = state[..., :26].copy()
            up, down = rng.random(active.shape)*10, rng.random(active.shape)*10
            for dt in (.025, .003125):
                upward, downward = dt*up, dt*down
                stay = 1-dt*(up+down)
                reference, event = apply_transition(active, stay, upward, downward,
                                                    np.empty_like(active[..., :-1]))
                actual, native_event = implementation.transition(active, stay, upward, downward, None)
                np.testing.assert_array_equal(actual, reference)
                np.testing.assert_array_equal(native_event, event)
                np.testing.assert_array_equal(implementation.solve(up, down, state[..., :26], dt),
                                              tridiagonal(up, down, state[..., :26], dt))
                for count in (1, 2, 4):
                    for order in (1, 2, 3):
                        actual = implementation.polynomial(active, up, down, dt, count, order)
                        expected = polynomial_active(active, up, down, dt, count, order)
                        for a, b in zip(actual, expected):
                            np.testing.assert_array_equal(a, b)

    def test_native_positivity_check_rejects_invalid_transition(self):
        active = np.ones((1, 8, 26))/26
        with self.assertRaises(ArithmeticError):
            kernel().polynomial(active, np.ones_like(active)*100, np.ones_like(active)*100,
                                .025, 1, 3)


if __name__ == "__main__":
    unittest.main()
