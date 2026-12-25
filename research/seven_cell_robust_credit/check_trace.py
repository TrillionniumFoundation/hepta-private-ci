"""Full clock range, offset Q24. Compare native HIA to signed integers."""
import ctypes
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random
import sys

H = 8 << 24
DAY = 86_400_000_000
MAX = 2**64-1


def link(path):
    op = ctypes.CDLL(str(path.resolve())).temporal_q24
    op.argtypes = (ctypes.c_uint64,)*4
    op.restype = ctypes.c_uint64
    return op


def check(path):
    op = link(path)
    counts = {"invalid": 0, "shared": 0, "stress": 0, "wide_denominator": 0,
              "wide_numerator": 0, "both_wide": 0}
    stream = sha256()

    def call(x, y, tau, dt, shared=False):
        result = op(x+H, y+H, tau, dt)-H
        num = tau*x + dt*y
        want = (1 if num >= 0 else -1)*(abs(num)//(tau+dt))
        if result != want or not min(x, y) <= result <= max(x, y):
            raise ValueError((x, y, tau, dt, result, want))
        if shared:
            stream.update(result.to_bytes(8, "big", signed=True))
        counts["shared" if shared else "stress"] += 1
        wide_d = tau+dt > MAX
        wide_n = tau*abs(x-y) > MAX
        counts["wide_denominator"] += wide_d
        counts["wide_numerator"] += wide_n
        counts["both_wide"] += wide_n and wide_d

    # Keep the interval representable by two strictly positive Rust clocks.
    values = (-H, -H+1, -17, -1, 0, 1, 17, H-1, H)
    for tau in (1, 2, 65537, 1 << 36, DAY-1, DAY):
        for dt in (1, 2, tau, tau+1, MAX-tau-1, MAX-tau, min(MAX-1, MAX-tau+1), MAX-1):
            for x, y in product(values, repeat=2):
                call(x, y, tau, dt, shared=True)
    for x, y, tau, dt in product(range(-9, 10), range(-9, 10), range(1, 15), range(1, 15)):
        call(x, y, tau, dt)
    rng = Random(648451)
    for i in range(150_000):
        x, y = rng.randint(-H, H), rng.randint(-H, H)
        tau = rng.randint(1, DAY)
        dt = (rng.randint(1, MAX), rng.randint(1, DAY),
              MAX-tau+rng.randint(0, tau), MAX)[i % 4]
        if i % 7 == 0:
            x, y, tau = -H, H, DAY
            dt = rng.randint(MAX-DAY, MAX)
        call(x, y, tau, dt)
    for i, invalid in enumerate(((2*H+1, MAX), (2*H+1, MAX), (0, DAY+1, MAX), (0,))):
        for value in invalid:
            args = [H, H, 1, 1]
            args[i] = value
            if op(*args) != MAX:
                raise ValueError(args)
            counts["invalid"] += 1
    return dict(counts=counts, shared_q24_be=stream.hexdigest(),
                library=sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2, sort_keys=True))
