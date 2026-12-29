"""NumPy reference for the repository's input-conditioned renewal profile.

The published two-state ODE is retained. This profile uses an observed duration
in seconds instead of a learned sigmoid clock. The positive low-pass bank is a
separate unit-DC-gain memory port, not the original theta convolution kernel.
"""

from fractions import Fraction
import math
import numpy as np

RHO = 0.5
KAPPA = 0.75
TAUS = (0.25, 2.0, 16.0)
SOURCE_COMMIT = "4d328bcbf01400e869a8cb0206411a577e471ec0"
SOURCE_PATH = "tools/hcsn/direct_stem_20261227/upstream/model.py"


def _channel_constants():
    d1 = Fraction(5, 9)
    d2 = (1 + 4 * d1) / 9
    s = Fraction(2, 3)
    r = (3 * d2 - s * d1) / (3 - s)
    j, k = 2 * (d2 - r), 1 + 2 * (1 - d2)
    w = 3 * j / 5
    u = (j + 6 * w) / 5
    b = (k / 2 + u - w) / 3
    a = k / 4 - b - u
    return float(a / b), float(u / b), float(w / b)


CALL_A, CALL_U, CALL_W = _channel_constants()


def channels(x):
    """Return the same Call, Put and Hit functions as the pinned parent."""
    x = np.asarray(x, dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError("nonfinite channel input")
    y = np.maximum(x, 0.0)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = gap**2 * (CALL_A * (2 + z) + CALL_U * (3 + 2 * z + z**2))
    call += CALL_W * (y * z**4 - gap)
    put = (1 + 3 * y) * np.exp(-3 * y)
    hit = np.where(x >= 0, (.625 + .5 * y) * z**2,
                   1 - .375 * np.exp(2 * np.minimum(x, 0)))
    return tuple(np.clip(v, 0, 1) for v in (call, put, hit))


def coefficients(signals, dt):
    """Exact frozen-input triangular map for a physical interval dt."""
    signals = np.asarray(signals, dtype=np.float64)
    if signals.shape != (4,) or not np.isfinite(signals).all():
        raise ValueError("four finite signals required")
    if np.any(signals < 0) or np.any(signals > 1):
        raise ValueError("signals outside [0,1]")
    if isinstance(dt, (bool, np.bool_)) or not math.isfinite(dt) or not 0 <= dt <= 3600:
        raise ValueError("duration outside [0,3600] seconds")
    call, put, hit = channels(.825 - 1.65 * signals)
    lam = RHO + hit
    equilibrium = RHO / lam
    db = np.full(4, math.exp(-KAPPA * dt))
    da = np.exp(-lam * dt)
    gap = (lam - KAPPA) * dt
    absolute = np.abs(gap)
    near = absolute < 1e-5
    safe = np.where(near, 1.0, absolute)
    slower = np.where(gap >= 0, db, da)
    integral = dt * slower * (-np.expm1(-absolute) / safe)
    series = dt * db * (1 + gap * (-.5 + gap * (1/6 - gap / 24)))
    integral = np.where(near, series, integral)
    g = KAPPA * .25 * hit * integral
    steady = (3 * call + 9 * put + 4 * equilibrium * hit) / 16
    rb = -np.expm1(-KAPPA * dt) * steady - g * equilibrium
    ra = -np.expm1(-lam * dt) * equilibrium
    return dict(db=db, g=g, rb=rb, da=da, ra=ra,
                call=call, put=put, hit=hit, dt=float(dt))


def step(boundary, ready, values):
    return (values["db"] * boundary + values["g"] * ready + values["rb"],
            values["da"] * ready + values["ra"])


def lowpass(memory, signals, dt):
    decay = np.broadcast_to(np.exp(-dt / np.asarray(TAUS)), (4, 3))
    source = np.broadcast_to(np.asarray(signals)[:, None], (4, 3))
    return decay * memory + (1 - decay) * source
