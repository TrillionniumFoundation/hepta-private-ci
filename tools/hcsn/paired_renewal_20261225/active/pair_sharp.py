"""Sharp bit budget by adaptive interval bounds and certified dyadic collisions."""

from pathlib import Path
import hashlib
import json
import math
from mpmath import iv
from rate_bounds import I, Jet, barrier
from phase_stability import outward
from pair_precision import bound

R = I(".85")
N = 256


def limit():
    stack = [(0, 0, 0)]
    counts = {}
    worst = 0
    area = 0
    while stack:
        level, i, j = stack.pop()
        grid = 2**level
        a = iv.pi * (I(1) / 6 + I([i, i + 1]) / (2 * grid))
        b = iv.pi * (I(1) / 6 + I([j, j + 1]) / (2 * grid)) / 2
        u, v, c = iv.cos(a), iv.cos(b), iv.cos(a + b)
        lower = u + v - 2 * c
        w = R * (-u + 4 * c) / 3
        if lower > 0:
            local = 12 * max(I(1), abs(w).b) / (R * lower)
            if local < 34:
                counts[level] = counts.get(level, 0) + 1
                worst = max(worst, outward(local)[1])
                area += 4 ** (20 - level)
                continue
        assert level < 20
        stack.extend(
            (level + 1, 2 * i + p, 2 * j + q) for p in range(2) for q in range(2)
        )
    assert area == 4**20
    return dict(by_level=counts, checked=sum(counts.values()), gain=worst)


def collision(i, j, bits):
    a = iv.pi * (I(1) / 6 + I(i) / (2 * N))
    b = iv.pi * (I(1) / 6 + I(j) / (2 * N)) / 2
    m = I(1) / 12 + I(i + j) / (8 * N) - I(3) / 4
    d = R / (12 * iv.pi) * (-iv.sin(a) + 2 * iv.sin(b) + 4 * iv.sin(a + b))
    words = []
    for y in (m + d, m - d):
        p = barrier(Jet(I(".09") + I(".009") * y)).x * 2**bits
        k = math.floor(float(p.a) + 0.5)
        assert p > k - I(".5") and p < k + I(".5")
        words.append(k)
    return words


def find():
    import torch
    from pair_clock import analytic
    from quotes import boundary

    torch.set_num_threads(1)
    s = torch.linspace(1 / 6, 2 / 3, N + 1, dtype=torch.float64)
    q = boundary(0.09 + 0.009 * analytic(*torch.cartesian_prod(s, s).unbind(-1)))
    out = []
    for bits in range(1, 19):
        seen = {}
        for k, value in enumerate((q * 2**bits).round().long().tolist()):
            key = tuple(value)
            if key in seen:
                left = divmod(seen[key], N + 1)
                right = divmod(k, N + 1)
                assert (
                    left != right
                    and collision(*left, bits) == collision(*right, bits) == value
                )
                out.append(dict(bits=bits, a=left, b=right, code=value))
                break
            seen[key] = k
        else:
            raise ArithmeticError(bits)
    return out


def run():
    info = bound(N + 1)
    boxes = limit()
    least = I(info["min_abs_price_deriv"])
    used = I(34) * 2 * N / (least * 2**19)
    assert used < 1
    records = find()
    return dict(
        sources={
            f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
            for f in [
                "pair_sharp.py",
                "pair_precision.py",
                "pair_clock.py",
                "../rate_bounds.py",
                "../quotes.py",
            ]
        },
        bound=boxes,
        used=outward(used)[1],
        collisions=records,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
