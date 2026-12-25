"""Sharp conditional information cost for a whole-string hit. Outward integer log bounds."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
import json
import math
import os
from pathlib import Path
import sys

from signal_dyadic import B, ZERO, ONE, q, require

TARGETS = (10, 25, 50, 75, 90)
DATES = (4, 5, 6, 8)


def uniform():
    vocab = ("bin lay place set".split(), "blue green red white".split(), "at by in with".split(),
             list("abcdefghijklmnopqrstuvxyz"), "zero one two three four five six seven eight nine".split(),
             "again now please soon".split())
    for words in product(*vocab):
        yield " ".join(words)[:16], 64000


def grouped(rows):
    rows = list(rows)
    unit = math.lcm(*{k for _, k in rows})
    require(sum(unit//n for _, n in rows) == unit)
    groups = []
    for t in DATES:
        nodes = defaultdict(Counter)
        for x, d in rows:
            require(len(x) == 16)
            nodes[x[:t]][x[8:]] += unit//d
        groups.extend(Counter(v.values()) for v in nodes.values())
    n = len(DATES)*unit
    require(sum(k*c for v in groups for k, c in v.items()) == n)
    return [(sorted(g.items(), reverse=True), n) for g in groups]


def log_small(n, d):
    require(d <= n <= 2*d)
    r = q(n-d, n+d)
    s = r.square()
    # 2 atanh(r) with 0 <= r <= 1/3. Bound the discarded positive tail geometrically.
    total, last = ZERO, r
    for j in range(44):
        total = total+last/q(2*j+1)
        last = last*s
    tail = last/(q(89)*(ONE-s))
    return q(2)*(total+B(0, tail.h))


LN2 = log_small(2, 1)


@lru_cache(maxsize=30000)
def bits(x):
    n, d = x.numerator, x.denominator
    require(n >= d > 0)
    k = max(0, n.bit_length()-d.bit_length())
    if n < (d << k):
        k -= 1
    require(k >= 0)
    return q(k)+log_small(n, d << k)/LN2


def box(z):
    return q(z.numerator, z.denominator)


def active(group, lam):
    v, n = group
    # Add an entire level at a time. Threshold ties put zero mass on the new labels.
    many = total = 0
    for k, mult in v:
        if k*(many*lam.denominator+lam.numerator) <= total*lam.denominator and many:
            break
        total += k*mult
        many += mult
    return many, total, n


def success(groups, lam):
    at = Counter()
    for g in groups:
        k, mass, n = active(g, lam)
        at[k] += mass
    return sum((lam+1)*mass/(n*(lam+k)) for k, mass in at.items())


def bounds(groups, target):
    if target <= success(groups, F(0)):
        return dict(bits=[0, 0], free=True)
    lo, hi = F(0), F(1)
    while success(groups, hi) < target:
        hi *= 2
    for _ in range(75):
        m = (lo+hi)/2
        if success(groups, m) < target:
            lo = m
        else:
            hi = m
    achieved = success(groups, hi)
    require(success(groups, lo) < target <= achieved)
    value = ZERO
    largest = 0
    for g in groups:
        k, mass, n = active(g, hi)
        largest = max(largest, k)
        amp = (hi+k)/mass
        z = F(0)
        for size, freq in g[0]:
            ratio = size*amp
            if ratio <= 1:
                continue
            z += freq*(ratio-1)/hi
            value = value+q(size*freq, n)*bits(ratio)
        require(z == 1)
    price = bits(hi+1)
    # Same multiplier, lower by the dual inequality, upper by the actual achieving channel.
    lower = box(target)*price-value
    upper = box(achieved)*price-value
    enclosure = B(lower.l, upper.h).report(12)
    require(0 <= enclosure[0] <= enclosure[1] <= enclosure[0]+2)
    return dict(bits=enclosure, free=False, largest_support=largest, theta_bits=price.report(12),
                success=box(achieved).report(12), multiplier=[hi.numerator, hi.denominator])


def compute(rows):
    g = grouped(rows)
    raw = success(g, F(0))
    return dict(digits=12, nodes=len(g), baseline=[raw.numerator, raw.denominator],
                targets={str(a): bounds(g, F(a, 100)) for a in TARGETS})


def main(stage):
    from hashlib import sha256
    files = ["spoken_rate.py", "signal_dyadic.py"]
    if stage == "grammar":
        law = uniform()
    else:
        from spoken_ceiling import empirical
        law = ((x, round(1./p)) for x, p in empirical(Path(os.environ["GRID_ROOT"]), stage))
        files.extend(["spoken_ceiling.py", f"spoken-{stage}-panel.json"])
    result = compute(law)
    print(stage, result["baseline"], {k: v["bits"] for k, v in result["targets"].items()})
    result.update(stage=stage, sources={k: sha256(Path(k).read_bytes()).hexdigest() for k in files})
    Path(f"spoken-{stage}-rate.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main(sys.argv[1])
