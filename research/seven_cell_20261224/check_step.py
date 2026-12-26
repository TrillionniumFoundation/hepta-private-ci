"""Exhaustive reduced domains, full-scale boundary cases, independent finite differences."""
import ctypes
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

L = 1 << 22
TOP = 2 * L
ERR = 1 << 35


def load(path):
    entry = ctypes.CDLL(str(path.resolve(strict=True))).mem_credit_step
    entry.argtypes = [ctypes.c_uint64] * 6
    entry.restype = ctypes.c_uint64
    return entry


def gain(row, candidate):
    p, n, s, b, h, _ = row
    delta = candidate - p
    return 2 * delta * (s - n * p) - (n + h) * delta ** 2 - 2 * b * abs(delta)


def check(entry, row, enumerate_interval=False):
    p, n, _, _, _, cap = row
    lo, hi = max(0, p - cap), min(TOP, p + cap)
    result = entry(*row)
    if not lo <= result <= hi:
        raise AssertionError((row, result, "domain"))
    if enumerate_interval:
        candidates = range(lo, hi + 1)
    else:
        candidates = [lo, hi, p, max(lo, result - 1), min(hi, result + 1), result]
    expected = max(candidates, key=lambda x: (gain(row, x), -abs(x - p)))
    if expected != result or (p != result and gain(row, result) <= 0):
        raise AssertionError((row, result, expected))
    return result


def suite(path):
    entry = load(path)
    counts = dict(exhaustive=0, boundary=0, random=0, invalid=0)
    for n in range(1, 9):
        for p, s, h, b, radius in product(range(9), range(8*n+1), (0, 1, 4), (0, 1, 2, 8), (0, 1, 4, 8)):
            check(entry, (p, n, s, b, h, radius), True)
            counts["exhaustive"] += 1
    for n, p, h, b, radius in product((1, 2, 4095, 4096), (0, 1, L, TOP-1, TOP),
                                       (0, 4096), (0, 1, ERR-1, ERR), (0, 1, TOP)):
        for s in (0, 1, n*p, n*TOP-1, n*TOP):
            check(entry, (p, n, s, b, h, radius))
            counts["boundary"] += 1
    rng = random.Random(241226)
    for _ in range(50000):
        n = rng.randint(1,4096)
        row = (rng.randint(0, TOP), n, rng.randint(0, n*TOP), rng.randint(0,n*TOP),
               rng.randint(0,4096), rng.randint(0,TOP))
        check(entry, row)
        counts["random"] += 1
    for i, bad in enumerate([TOP+1,4097,TOP+1,ERR+1,4097,TOP+1]):
        for value in [bad, 2**64-1] + ([0] if i == 1 else []):
            row = [L,1,L,0,0,TOP]
            row[i] = value
            if entry(*row) != TOP+1:
                raise AssertionError(row)
            counts["invalid"] += 1
    return {"sha256": sha256(path.read_bytes()).hexdigest(), "checked": counts,
            "native_calls": sum(counts.values()), "mismatches": 0}


if __name__ == "__main__":
    print(json.dumps(suite(Path(sys.argv[1])), indent=2))
