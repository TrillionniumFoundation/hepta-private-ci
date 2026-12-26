"""Exact finite observation purchase. All reported costs use integer multiplicities."""
from collections import Counter
import ctypes as c
from fractions import Fraction
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import sys

H = 8
MAX64 = (1 << 64) - 1
SET = tuple(range(-8, 0)) + tuple(range(1, 9))
UNKNOWN = sum(1 << (8 + x) for x in SET)
PRICE = (0, 1, 4, 16, 64)


def expect(ok, *info):
    if not ok:
        raise ValueError(info)


def load(directory, name, nargs):
    file = (directory / (name + ".so")).resolve(strict=True)
    fn = getattr(c.CDLL(str(file)), name)
    fn.argtypes = [c.c_uint64]*nargs
    fn.restype = c.c_uint64
    return fn, sha256(file.read_bytes()).hexdigest()


@cache
def values(mask):
    return tuple(x for x in SET if (1 << (8+x)) & mask)


@cache
def ending(mask):
    vals = values(mask)
    # Direct enumeration. Pick the smaller action on an equal loss.
    return min((sum((x-a)**2 for x in vals), a) for a in range(-8, 9))


def histories():
    # A complete path yields a flat posterior on its feasible signed means.
    counts = Counter({UNKNOWN: 1})
    yield 0, counts
    for k in range(1, 65):
        out = Counter()
        for mask, mult in counts.items():
            for y in range(-6, 16):
                nxt = sum(1 << (8+x) for x in values(mask) if abs(abs(x)-y) <= 7)
                if nxt:
                    out[nxt] += mult
        counts = out
        expect(sum(m*len(values(mask)) for mask, m in counts.items()) == 16*15**k, "history", k)
        if k in (4, 64):
            yield k, counts


class Native:
    def __init__(self, directory):
        self.observe, f = load(directory, "pilot_filter", 2)
        self.backup, b = load(directory, "pilot_value", 6)
        self.hashes = {"pilot_filter": f, "pilot_value": b}
        self.checks = Counter()

    @cache
    def children(self, mask):
        out = Counter()
        for y in range(-15, 16):
            expected = sum(1 << (x+8) for x in values(mask) if abs(x-y) <= 7)
            nxt = self.observe(mask, y+15)
            self.checks["filter"] += 1
            expect(nxt == expected, "filter", mask, y, nxt, expected)
            if nxt:
                out[nxt] += 1
        expect(sum(len(values(s))*m for s, m in out.items()) == 15*len(values(mask)), "mass")
        return out

    @cache
    def dynamic(self, mask, h, price):
        # Units = sum over feasible latent means and 15**h possible noise strings.
        vals = values(mask)
        n = len(vals)
        denom = n*15**h
        future = probes = 0
        if h:
            for nxt, ways in self.children(mask).items():
                child, count, _ = self.dynamic(nxt, h-1, price)
                future += ways*child
                probes += ways*count
        packed = self.backup(n, sum(8+x for x in vals), sum((8+x)**2 for x in vals),
                             h, price, future)
        self.checks["backup"] += 1
        stop, action = ending(mask)
        stop *= 15**h
        buy = h > 0 and price*denom + future < stop
        value = price*denom + future if buy else stop
        expect((packed//64, (packed % 64)//2-8, bool(packed & 1)) == (value, action, buy),
               "Bellman", mask, h, price, packed, value, action, buy)
        if n == 2 and vals[0] == -vals[1]:
            d = vals[1]
            q = min(Fraction(2*d, 15), Fraction(1))
            gain = (1-(1-q)**h)*max(0, d*d-price/q)
            expect(Fraction(value, denom) == d*d-gain, "revelation", vals, h, price)
            self.checks["closed_form"] += 1
        return packed//64, probes+denom if packed & 1 else 0, bool(packed & 1)

    @cache
    def fixed(self, mask, h):
        if not h:
            return ending(mask)[0]
        return sum(w*self.fixed(s, h-1) for s, w in self.children(mask).items())

    @cache
    def myopic(self, mask, h, price):
        if not h or not self.dynamic(mask, 1, price)[2]:
            return ending(mask)[0]*15**h, 0
        probes = len(values(mask))*15**h
        risk = price*probes
        for s, w in self.children(mask).items():
            child, cnt = self.myopic(s, h-1, price)
            probes += w*cnt
            risk += w*child
        return risk, probes

    def evaluate(self, k, histories, price):
        sums = Counter()
        for mask, mult in histories.items():
            d = len(values(mask))*15**H
            hold = ending(mask)[0]*15**H
            value, probes, _ = self.dynamic(mask, H, price)
            fixed, t = min((self.fixed(mask, j)*15**(H-j) + price*d*j, j) for j in range(H+1))
            short, count = self.myopic(mask, H, price)
            expect(value <= min(fixed, short) and fixed <= hold and probes <= H*d, mask, price)
            costs = {"hold": hold, "adaptive": value, "adaptive_n": probes, "fixed": fixed,
                     "fixed_n": t*d, "myopic": short, "myopic_n": count,
                     "fixed_minus_adaptive": fixed-value, "myopic_minus_adaptive": short-value}
            sums.update({name: val*mult for name, val in costs.items()})
        denom = 16*15**(k+H)
        expect(Fraction(sums["hold"], denom) == Fraction(51, 2), "prior")
        return {"k": k, "price": price, "masks": len(histories),
                "normalized": {name: float(Fraction(num, denom)) for name, num in sums.items()},
                "exact": {name: str(Fraction(num, denom)) for name, num in sums.items()}}

    def edges(self):
        for mask, value in ((0, 15), (256, 0), (UNKNOWN, 31), (1<<17, 7), (MAX64, MAX64)):
            expect(self.observe(mask, value) == 1 << 17, "filter error")
            self.checks["invalid"] += 1
        for i, bad in enumerate((17, 257, 4097, 9, 65, 2624400000001)):
            for val in (bad, MAX64):
                row = [2, 16, 130, 2, 4, 0]
                row[i] = val
                expect(self.backup(*row) == MAX64, "range", row)
                self.checks["invalid"] += 1
        for row in ((0,0,0,0,0,0), (1,17,0,1,0,0), (1,1,0,1,1,0), (1,1,17,0,0,0)):
            expect(self.backup(*row) == MAX64, "moments", row)
            self.checks["invalid"] += 1


def main(directory):
    native = Native(directory)
    native.edges()
    results = [native.evaluate(k, ways, price) for k, ways in histories() for price in PRICE]
    return {"sha256": native.hashes, "checks": dict(native.checks), "horizon": H,
            "prior": "uniform signed integer 1..8", "noise_variance_add_to_each_risk": "56/3",
            "mismatches": 0, "rows": results}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), sort_keys=True, indent=2))
