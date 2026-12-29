"""Independent matrix-flow regressions for long frozen renewal intervals."""
import unittest

import numpy as np
import torch
from scipy.linalg import expm
from scipy.optimize import brentq

from tools.hcsn.direct_stem_20261227.upstream.model import (
    BOUNDARY_RATE, CHANNEL_BIAS, affine_coefficients, channels,
)


def _coefficients(point, lo, hi):
    q = affine_coefficients(point[0], point[1], lo, hi)
    return torch.stack(tuple(q[k] for k in ("db", "g", "rb", "da", "ra")))


def _generator(point, lo, hi):
    drive, time = point
    dt = lo + (hi - lo) * torch.sigmoid(time)
    call, put, hit = channels(CHANNEL_BIAS - drive)
    zero = torch.zeros_like(drive)
    one = torch.ones_like(drive)
    matrix = torch.stack((
        torch.stack((-BOUNDARY_RATE * one, BOUNDARY_RATE * .25 * hit,
                     BOUNDARY_RATE * (3 * call + 9 * put) / 16)),
        torch.stack((zero, -(.5 + hit), .5 * one)),
        torch.stack((zero, zero, zero)),
    ))
    return matrix * dt


def _matrix_coefficients(point, lo, hi):
    flow = torch.matrix_exp(_generator(point, lo, hi))
    return torch.stack((flow[0, 0], flow[0, 1], flow[0, 2],
                        flow[1, 1], flow[1, 2]))


class LongDurationTests(unittest.TestCase):
    def test_coefficients_and_invariant_box_against_independent_exponential(self):
        # Both rate-gap signs and the real steady-state limit are exercised.
        # The old negative-gap expression produced inf * 0.
        for dtype in (torch.float32, torch.float64):
            tolerance = 2e-6 if dtype == torch.float32 else 2e-11
            for duration in (.05, 1., 100., 1000., 10000.):
                for drive in (-4., 0., 4.):
                    with self.subTest(dtype=dtype, duration=duration, drive=drive):
                        point = torch.tensor([drive, .2], dtype=dtype)
                        actual = _coefficients(point, duration, duration)
                        matrix = _generator(point.double(), duration, duration)
                        reference = expm(matrix.numpy())
                        expected = reference[(0, 0, 0, 1, 1), (0, 1, 2, 1, 2)]
                        self.assertTrue(bool(torch.isfinite(actual).all()))
                        np.testing.assert_allclose(actual.numpy(), expected,
                                                   rtol=tolerance, atol=tolerance)
                        db, g, rb, da, ra = actual
                        for b0 in (0., 1.):
                            for a0 in (0., 1.):
                                state = torch.stack((db * b0 + g * a0 + rb,
                                                     da * a0 + ra))
                                self.assertTrue(bool((state >= -tolerance).all()))
                                self.assertTrue(bool((state <= 1 + tolerance).all()))

    def test_first_and_second_derivatives_against_matrix_exponential(self):
        crossing = brentq(
            lambda drive: float(channels(torch.tensor(CHANNEL_BIAS - drive,
                                    dtype=torch.float64))[2]) - .25,
            -4., .8,
        )
        weights = torch.tensor([.3, -.7, 1.1, 2.3, -1.9], dtype=torch.float64)
        cases = [(-4., .05, 1.), (-4., 800., 1200.), (0., .05, 1.),
                 (4., .05, 1.), (crossing, .05, 1.),
                 (crossing - 1e-3, .05, 1.), (crossing + 1e-3, .05, 1.)]
        for drive, lo, hi in cases:
            with self.subTest(drive=drive, lo=lo, hi=hi):
                point = torch.tensor([drive, .2], dtype=torch.float64,
                                     requires_grad=True)
                actual = lambda x: (_coefficients(x, lo, hi) * weights).sum()
                expected = lambda x: (_matrix_coefficients(x, lo, hi) * weights).sum()
                for operation in (torch.autograd.functional.jacobian,
                                  torch.autograd.functional.hessian):
                    got, want = operation(actual, point), operation(expected, point)
                    self.assertTrue(bool(torch.isfinite(got).all()))
                    torch.testing.assert_close(got, want, rtol=2e-5, atol=8e-8)

    def test_long_interval_gradcheck_and_gradgradcheck(self):
        point = torch.tensor([-4., .2], dtype=torch.float64, requires_grad=True)
        flow = lambda x: _coefficients(x, 800., 1200.)
        self.assertTrue(torch.autograd.gradcheck(flow, (point,), eps=2e-5,
                                                atol=2e-8, rtol=2e-5))
        self.assertTrue(torch.autograd.gradgradcheck(flow, (point,), eps=2e-5,
                                                    atol=2e-8, rtol=2e-5))

    def test_extreme_representable_interval_derivatives_are_finite(self):
        # torch.where evaluates both branches. The unused Taylor polynomial
        # must not overflow and contaminate an otherwise finite pullback.
        for dtype in (torch.float32, torch.float64):
            point = torch.tensor([-4., .2], dtype=dtype, requires_grad=True)
            value = lambda x: _coefficients(x, 1e18, 1e20).sum()
            self.assertTrue(bool(torch.isfinite(value(point))))
            self.assertTrue(bool(torch.isfinite(
                torch.autograd.functional.jacobian(value, point)).all()))
            self.assertTrue(bool(torch.isfinite(
                torch.autograd.functional.hessian(value, point)).all()))


if __name__ == "__main__":
    torch.set_num_threads(1)
    unittest.main()
