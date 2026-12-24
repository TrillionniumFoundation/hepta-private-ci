"""Rational enclosure proof for a fixed eight-step bilinear population table."""

from fractions import Fraction as F
from hashlib import sha256
import json

import numpy as np

from cohort import Table


def ceil(x):
    return -(-x.numerator // x.denominator)


def verify(quadratic=False):
    fields = Table()
    data = fields.bank[0].numpy()
    rest = fields.rest.numpy()
    if not (data.shape == (3, 769, 193) and np.isfinite(data).all() and np.abs(data).max() < 8):
        raise ValueError("unexpected bank")
    if not (
        (data[0, 0] == 1).all() and data[0, -1].min() >= 0 and (np.diff(data[0], axis=0) <= 0).all()
    ):
        raise ValueError("survival monotonicity")
    # Binary scaling is exact. Conservative integer endpoints include the original FP64 table.
    K = 2**40
    s, c, p = np.floor(data * K).astype(np.int64)
    m = 8 * c + 6 * (p - s)
    lower, upper = m - 6, m + 14
    offset = 6 - 8 * F(float(rest[0])) - 6 * F(float(rest[1]))
    width = F(17, 100)
    hop = ceil(width * 256)
    weights = [F(1), F(0), F(0)]
    boundary = [F(0)]
    rows = []
    pad = int(quadratic)
    for t in range(1, 9):
        hi, lo = offset, offset
        dh = hit = F(0)
        terms = []
        for r in [0] + list(range(3, t)):
            w = weights[r]
            col = slice(96, 97) if not r else slice(int((F(15, 100) - boundary[r]) * 640), 184)
            col = slice(col.start - pad, col.stop + pad)
            # Enclose both endpoint columns for every possible reset distance.
            if col.start < 0 or col.stop > 193:
                raise ValueError("distance range")
            n = t - r
            l = (3 * n * 256) // 100 - pad
            u = ceil(width * n * 256) + pad
            high = F(int(upper[l : u + 1, col].max()), K)
            low = F(int(lower[l : u + 1, col].min()), K)
            slope = F(int((lower[l + 1 : u + 1, col] - upper[l:u, col]).min()) * 256, K)
            # Only the initial mass has a positive lower bound independent of the input.
            hi += w * (max(0, high) if r else high)
            lo += w * (min(0, low) if r else low)
            dh += w * (min(0, slope) if r else slope)
            # Any actual clock step is <= hop rows. A whole-row shift
            # preserves interpolation weights. Survival at release is exactly one.
            a = 3 * (n - 1) * 256 // 100 - pad
            b = ceil(width * (n - 1) * 256) + 1 + pad
            if quadratic and n == 1:
                drop = 1 - F(int(s[hop + 1, col].min()), K)
            else:
                drop = F(int((s[a:b, col] + 1 - s[a + hop : b + hop, col]).max()), K)
            hit += w * drop
            terms.append(
                dict(
                    birth=r,
                    age_rows=[l, u],
                    distance_cols=[col.start, col.stop - 1],
                    slope_floor_1e6=int((slope * 10**6) // 1),
                    mass_cap_1e3=int(w * 1000),
                )
            )
        # tanh(z) <= max(0,z), exact upper endpoints rounded out to thousandths.
        bound = F(35, 100) * boundary[-1] + F(8775, 100000) * max(0, hi)
        boundary.append(F(ceil(bound * 1000), 1000))
        weights.append(F(ceil(hit * 1000), 1000))
        if not (
            dh > F(80 if quadratic else 113, 1000)
            and -2 < lo <= hi < 2
            and 0 < boundary[-1] < F(135, 1000)
        ):
            raise ArithmeticError((t, dh, lo, hi))
        rows.append(
            dict(
                frame=t,
                boundary_cap_1e3=int(boundary[-1] * 1000),
                fire_cap_1e3=int(weights[-1] * 1000),
                slope_floor_1e6=int(dh * 10**6 // 1),
                min_input_1e3=int(lo * 1000 // 1),
                max_input_1e3=ceil(hi * 1000),
                terms=terms,
            )
        )
    return dict(table=sha256(data.tobytes() + rest.tobytes()).hexdigest(), bits=40, rows=rows)


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
