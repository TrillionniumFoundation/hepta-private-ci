"""Exact-arithmetic replay of the known law and one finite-sample certificate.

Use a separate scalar implementation. Only the sample counts are inputs;
the probability interval construction is independently checked here.
"""

import json
from fractions import Fraction as F
from functools import lru_cache
from math import factorial, isqrt
from pathlib import Path

from exact import ARMS, stop, terms


def enclosure(counts, n):
    scale = 2**24
    k = isqrt((6 * scale**2) // n)
    if n * k * k < 6 * scale**2:
        k += 1
    e = F(k, scale)
    if not n * e * e >= 6 or not n * (e - 1 / F(scale)) ** 2 < 6:
        raise ValueError("wrong radius")
    return [(max(0, F(num, n) - e), F(num, n), min(1, F(num, n) + e)) for num in counts]


def blend(fail, win, prob):
    return fail + prob * (win - fail)


def one(context, interval):
    @lru_cache(None)
    def parameters(s, a):
        successor, p, fee, chi = terms(context, s, a)
        i, r = divmod(a - 1, 2)
        key = 4 * ((context >> i) & 1) + 2 * ((s >> (i ^ 1)) & 1) + r
        lo, mid, hi = (p, p, p) if interval is None else interval[key]
        return successor, lo, mid, hi, fee, chi

    @lru_cache(None)
    def adaptive(steps, s, robust):
        best = stop(context, s)
        if steps:
            fail_y = adaptive(steps - 1, s, robust)
            for a in ARMS:
                successor, lo, mid, hi, fee, chi = parameters(s, a)
                win_y = adaptive(steps - 1, successor, robust)
                fail = fail_y - fee - chi * fail_y**2
                win = win_y - fee - chi * win_y**2
                prob = (lo if win >= fail else hi) if robust else mid
                best = max(best, blend(fail, win, prob))
        if not 0 <= best <= 1:
            raise ValueError("value domain")
        return best

    @lru_cache(None)
    def tangent(steps, s, a):
        _, _, _, _, fee, chi = parameters(s, a)
        v = adaptive(steps, s, False)
        slope = 1 - 2 * chi * v
        if slope <= 0:
            raise ValueError("monotonicity")
        return slope, chi * v * v - fee

    @lru_cache(None)
    def blind(seq, remaining, s):
        if not seq:
            return stop(context, s)
        a = seq[0]
        successor, lo, _, hi, _, _ = parameters(s, a)

        def branch(t):
            slope, bias = tangent(remaining - 1, t, a)
            return slope * blind(seq[1:], remaining - 1, t) + bias

        fail, win = branch(s), branch(successor)
        return blend(fail, win, hi if win >= fail else lo)

    candidates = [()]
    for _ in range(3):
        candidates = [()] + [(a, *seq) for a in ARMS for seq in candidates]
    if len(set(candidates)) != 585:
        raise AssertionError("incomplete plan space")
    upper = max(blind(seq, 3, 0) for seq in candidates)
    return adaptive(3, 0, True), upper


def certificate(interval):
    rows = [one(z, interval) for z in range(16)]
    lo, up = (sum(col) / 16 for col in zip(*rows, strict=True))
    return {
        "lower": str(lo),
        "upper": str(up),
        "gap": str(lo - up),
        "gap_float": float(lo - up),
        "positive_contexts": sum(a > b for a, b in rows),
    }


if __name__ == "__main__":
    reference = json.loads((Path(__file__).parent / "confidence_v1.json").read_bytes())
    chosen = next(r for r in reference["seed71"] if r["observations"] == 65536)
    finite = certificate(enclosure(chosen["successes"], 8192))
    exact = certificate(None)
    if (
        abs(finite["gap_float"] - chosen["certificate"]) > 1e-13
        or F(finite["gap"]) <= 0
    ):
        raise AssertionError("finite interval proof")
    if (
        abs(float(F(exact["upper"])) - reference["truth_reference"]["blind_upper"])
        > 1e-13
    ):
        raise AssertionError("reference upper")
    # Sum_{j<=32} 12^j/j! < exp(12) gives a rational bound on the union risk.
    risk = F(2560) / sum(F(12**j, factorial(j)) for j in range(33))
    if risk >= F(16, 1000):
        raise AssertionError("too large")
    out = {
        "synthetic": True,
        "truth": exact,
        "sample_seed": 71,
        "observations": 65536,
        "sample": finite,
        "family_failure_upper": str(risk),
        "family_failure_upper_float": float(risk),
    }
    print(exact["gap_float"], finite["gap_float"], float(risk))
    with Path("certificate_v1.json").open("x") as f:
        print(json.dumps(out, indent=2), file=f)
