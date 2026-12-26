"""Cross-check the integer pair with the exact floating-point transfer.

Run python3 -m hia.check_hx in the directory containing hx_reference.py.
The grid sweep is arithmetic emulation, not a native performance benchmark.
"""
from dataclasses import asdict
import json
import numpy as np
from scipy.optimize import brentq

from hx_reference import HX
from .gate import Q, RADIX


def check():
    hx = HX()
    x = np.unique(np.r_[np.linspace(-1, 5, 65537), np.geomspace(1e-14, 1e-2, 8193), 0.])
    _, f, p = hx.channels(x)
    _, fx, px = hx.channels_dx(x)
    z = np.rint(Q * f).astype(np.int64).clip(0, Q)
    packed = ((z * (2 * Q - z) + Q // 2) // Q) * RADIX + 2 * (Q - z)
    v, d = divmod(packed, RADIX)
    max_value_error = float(np.max(np.abs(v / Q - p)))
    max_slope_error = float(np.max(np.abs((d / Q) * fx - px)))
    fx_bound = 2 * abs(hx.a) + np.sqrt(2 / np.pi) / hx.s
    if (max_value_error > 1.5 / Q or max_slope_error > fx_bound / Q
            or np.any((x <= 0) & ((d != 0) | (v != Q)))):
        raise ValueError("Q24 error bound or boundary mismatch")

    # Determine right edges of rounded-output and rounded-slope plateaus.
    def threshold(delta):
        return float(brentq(lambda xx: float(1 - hx.hit(xx) - delta), 0, 1, xtol=1e-15))

    return dict(profile=asdict(hx), count=int(x.size), max_value_error=max_value_error,
                max_chained_slope_error=max_slope_error,
                theoretical_value_bound=1.5 / Q, theoretical_slope_bound=fx_bound / Q,
                value_plateau_right=threshold((int(np.sqrt(Q / 2)) + 0.5) / Q),
                slope_plateau_right=threshold(.5 / Q),
                value_plateau_with_nonzero_slope_samples=int(np.sum((v == Q) & (d > 0))))


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
