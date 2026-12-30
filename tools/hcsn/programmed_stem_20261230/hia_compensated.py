"""A slow-mode reference for HIA high limbs plus a carried signed residual.

Each state and gain uses a Q48 head and a signed Q96 residual. The drive
stays at Q48. Exactly one call to the original HIA Q24 interpolation forms
the leading quotient for each update, with integer corrections on the host.
The output conversion and spectral aggregation stay in binary64.
"""
import math

import numpy as np

if __package__:
    from .hia_theta import Q, _native_lerp, _wide, positive_grid
else:
    from hia_theta import Q, _native_lerp, _wide, positive_grid


S = Q * Q
D = S * S


def _carry(a, e, b, t, d, w):
    """Correct w=round_even(a+(b-a)*t/S) with exact host integers.

    The state numerator is a*S+e and the gain numerator is t*S+d.
    Define r=a*S+(b-a)*t-w*S. The ideal next numerator is
    w*S + r + e + ((b-a)*d*S - e*(t*S+d))/D.
    On a half tie the sign of r depends on which side rounded to even.
    """
    r = ((b - a) * t) % S
    if 2 * r > S:
        r -= S
    elif 2 * r == S:
        r = a * S + (b - a) * t - w * S
    q, remainder = divmod((b - a) * d * S - e * (t * S + d), D)
    low = r + e + q
    low += int(2 * remainder > D or (2 * remainder == D and (low & 1)))
    # Re-center the residual, retaining the entire nearest-even numerator.
    carry, low = divmod(low, S)
    high = w + carry
    if 2 * low > S or (2 * low == S and (high & 1)):
        high += 1
        low -= S
    return high, low


class CompensatedTheta:
    """Unit-DC recurrence using a Q96 state, with a Q48 drive and HIA high limb."""

    def __init__(self, tolerance=1e-6, rho=1.0, native=True):
        self.rates, self.weights, self.spectral_bound = positive_grid(tolerance, rho)
        self._fn = _native_lerp() if native else None
        self.native_calls = 0
        self.reset()

    def reset(self):
        self.high = self.residual = None
        self.mode_error = np.zeros_like(self.rates)

    @property
    def error_bound(self):
        return float(self.mode_error @ self.weights)

    def step(self, x, dt=1.0):
        x = np.asarray(x)
        if (not math.isfinite(dt) or dt < 0 or not x.size or x.dtype.kind not in "fiub"
                or not np.isfinite(x).all() or x.min() < 0 or x.max() > 1):
            raise ValueError("Need nonnegative duration and finite unit-box drive")
        shape = x.shape + self.rates.shape
        if self.high is None:
            self.high = np.zeros(shape, np.int64)
            self.residual = np.zeros(shape, np.int64)
        if self.high.shape != shape:
            raise ValueError("Channel shape changed without reset")
        with np.errstate(over="ignore", under="ignore"):
            g = -np.expm1(-self.rates * dt)
        x = np.asarray(x, dtype=np.float64)
        b = np.rint(x[..., None] * S).astype(np.int64)
        t = np.rint(g * S).astype(np.int64)
        # Exact power-of-two scaling. The subtraction is exact by Sterbenz
        # (or a subtraction of zero), so this identifies the nearest Q96 gain.
        d = np.rint((g * S - t) * S).astype(np.int64)
        w = _wide(self.high, b, t, self._fn)
        if self._fn is not None:
            self.native_calls += w.size
        operands = np.broadcast_arrays(self.high, self.residual, b, t, d, w)
        words = (_carry(*map(int, row)) for row in zip(*(op.flat for op in operands)))
        result = np.asarray(list(words), dtype=np.int64).reshape(shape + (2,))
        self.high, self.residual = result[..., 0], result[..., 1]
        # Relative to exact arithmetic on the same binary64 drives and gains.
        # E' <= (1-g)*E + g*0.5/S + |g-G/D| + 0.5/D.
        # Both gain and final rounding are exact at gain 0 or 1.
        self.mode_error = (1 - g) * self.mode_error + (0.5 / S) * g + (
            ((g != 0) & (g != 1)) * (1.0 / D)
        )
        return np.asarray((self.high / S + self.residual * (1.0 / D)) @ self.weights)
