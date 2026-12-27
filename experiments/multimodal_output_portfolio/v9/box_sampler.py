"""Compile and execute finite-bit robust strategy mixtures.

Running a table requires only Python's standard library. Compilation and
audit additionally use the exact finite-world implementation. The caller
provides one independent uniform unsigned integer and a causal bit reader.
"""

import bisect
import itertools
import json
import math
from fractions import Fraction as F
from pathlib import Path


class Table:
    """Validate and freeze the entire action tree before consuming a ticket."""

    def __init__(self, entry):
        self.bits = entry["bits"]
        if type(self.bits) is not int or self.bits not in (8, 16, 32):
            raise ValueError("unknown ticket width")

        def tree(p, mask=0, left=4):
            if not isinstance(p, (tuple, list)):
                raise ValueError("invalid strategy")
            if not p:
                return ()
            if len(p) != 3 or type(p[0]) is not int or not 0 <= p[0] < 4:
                raise ValueError("invalid action")
            j = p[0]
            nxt = mask | 1 << j
            remaining = left - (1, 2, 1, 2)[j]
            if remaining < 0 or mask == nxt:
                raise ValueError("invalid path budget or repeated head")
            return j, tree(p[1], nxt, remaining), tree(p[2], nxt, remaining)

        policies, ends = [], []
        total = 0
        for p, count in entry["pieces"]:
            if type(count) is not int or count <= 0:
                raise ValueError("invalid integer count")
            total += count
            policies.append(tree(p))
            ends.append(total)
        if total != 1 << self.bits:
            raise ValueError("ticket coverage incomplete")
        self.ends, self.policies = tuple(ends), tuple(policies)

    def choose(self, ticket):
        if type(ticket) is not int or not 0 <= ticket < (1 << self.bits):
            raise ValueError("invalid ticket")
        return self.policies[bisect.bisect_right(self.ends, ticket)]

    def execute(self, getbits, read):
        """Only selected heads receive a read call. Return delivered bits and work."""
        p = self.choose(getbits(self.bits))
        word, cost = 0, 0
        while p:
            j, zero, one = p
            bit = read(j)
            if type(bit) is not int or bit not in (0, 1):
                raise ValueError("invalid read")
            cost += (1, 2, 1, 2)[j]
            word |= bit << j
            p = one if bit else zero
        return word, cost


def weights(entry):
    def immutable(p):
        return tuple(immutable(v) for v in p) if isinstance(p, list) else p
    pairs = [(immutable(p), F(str(x))) for p, x in entry["weights"]]
    total = sum(w for _, w in pairs)
    if any(w < 0 for _, w in pairs) or abs(total - 1) >= F(1, 10**10):
        raise ValueError("invalid mixture")
    return {p: w / total for p, w in pairs}


def allocate(a, b, t, bits):
    keys = sorted(set(a) | set(b))
    scaled = [((1 - t) * a.get(k, 0) + t * b.get(k, 0)) * (1 << bits) for k in keys]
    counts = [math.floor(x) for x in scaled]
    order = sorted(range(len(keys)), key=lambda i: counts[i] - scaled[i])
    for i in order[:(1 << bits) - sum(counts)]:
        counts[i] += 1
    return [(k, n) for k, n in zip(keys, counts, strict=True) if n]


def audit(pieces, bits, worlds, target):
    from test_law_control import P, M
    hmax = mmax = F(0)
    for world in worlds:
        counts = [sum(world[p][i] * n for p, n in pieces) for i in range(17)]
        h = sum((counts[i + 1] - (target[i] << bits)) ** 2 for i in range(16))
        hmax = max(hmax, F(h, (P << bits) ** 2))
        mmax = max(mmax, F(counts[0], M << bits))
    return hmax, mmax


def compile_tables():
    from test_law_control import enumerate_exact
    src = json.loads(Path(__file__).with_name("robust_box_results.json").read_text())
    out = {}
    for drop in (2, 5, 10, 15):
        entry = src[f"{drop}/adaptive"]
        primary, anchor = weights(entry["0.03"]), weights(entry["feasibility"])
        worlds = []
        for corner in itertools.product(*[(x, x-drop) for x in (88, 91, 86, 89)]):
            world, target = enumerate_exact(True, corner)
            worlds.append(world)
        for bits in (8, 16, 32):
            best = None
            seen = set()
            for t in [F(0)] + [F(1, 2**j) for j in range(bits, -1, -1)]:
                pieces = allocate(primary, anchor, t, bits)
                if tuple(pieces) in seen:
                    continue
                seen.add(tuple(pieces))
                h, m = audit(pieces, bits, worlds, target)
                if t == 0:
                    naive = h
                if h <= F(".03") and (best is None or m < best[0]):
                    best = m, t, h, pieces
            if best is None:
                raise ArithmeticError("restricted rounding search found no feasible table")
            m, t, h, pieces = best
            rec = dict(bits=bits, pieces=pieces, anchor_fraction=str(t),
                       uncorrected_worst_h=float(naive), worst_h=float(h),
                       worst_moment=float(m), worst_loss_ce=math.log(float(m))/(40*math.log1p(.03)))
            Table(rec)
            out[f"{drop}/{bits}"] = rec
        enumerate_exact.cache_clear()
    return out


if __name__ == "__main__":
    print(json.dumps(compile_tables(), separators=(",", ":"), allow_nan=False))
