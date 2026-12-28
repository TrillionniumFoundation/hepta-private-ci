"""Verify sequential certificates using full reply strings and forward replay."""
from collections import defaultdict
from decimal import Decimal as D, getcontext
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import product
from math import prod
from pathlib import Path
import json
import sys

from massive_panel import body, digest, require
from risk_input import inputs
from sequential_bits import Rule, extrema, natural, walk

getcontext().prec = 90
PIN = "cefac9554576f08f08fab9441420090266f38bd9c60146236f6b7abb33e5a261"
OLD, NEW = Rule(3, 3, 11), Rule(5, 2, 15)
RHO_PPM = (0, 1, 10, 100, 250, 500, 1000, 2500, 5000, 10000, 50000, 100000, 1000000)


def oracle(bits, rule):
    for i in range(1, rule.cap + 1):
        s = 2 * sum(bits[:i]) - i
        if s >= rule.positive or s <= -rule.negative or i == rule.cap:
            return s > 0, i
    raise RuntimeError("no decision")


@lru_cache(None)
def channel(rule):
    # Pre-generate replies even after stopping. Every string has weight
    # 19**successes / 20**cap when conditioning on the true bit.
    total = [[0, 0], [0, 0]]
    for bits in product((False, True), repeat=rule.cap):
        choice, length = oracle(bits, rule)
        stream = iter(bits)
        require(rule.poll(stream.__next__) == (choice, length), "reply or stopping time")
        require(tuple(stream) == bits[length:], "overread")
        for truth in (0, 1):
            weight = 19 ** bits.count(bool(truth))
            total[truth][0] += weight * choice
            total[truth][1] += weight * length
    result = []
    for j, pair in enumerate(total):
        pair = tuple(F(v, 20 ** rule.cap) for v in pair)
        require(pair == walk(rule, F((1, 19)[j], 20)), "channel")
        result.append(tuple(D(v.numerator) / v.denominator for v in pair))
    for bad in (None, 0, 1, "yes", 0.0):
        try:
            rule.poll(lambda: bad)
        except ValueError:
            continue
        raise RuntimeError("nonboolean answer")
    return tuple(result)


def mixture(rule, rho):
    # A common flip per question with probability rho, independent otherwise.
    common = [oracle((False,) * rule.cap, rule)[1], oracle((True,) * rule.cap, rule)[1]]
    for truth, (p, c) in enumerate(channel(rule)):
        r = D((1, 19)[truth]) / 20
        yield ((1-rho)*p + rho*r, (1-rho)*c + rho*((1-r)*common[0] + r*common[1]))


def forward(info, old, new, rho):
    k, m, events, disputed = info
    (e, co), (t_old, co_true) = mixture(old, rho)
    require(t_old + e == 1 and co == co_true, "old symmetry")
    (f, cn), (t, cy) = mixture(new, rho)
    # Independent Bernoulli convolution of decisive old requests.
    dist = [D(1)]
    for _ in range(k):
        dist = [(1-e)*x + e*y for x,y in zip(dist+[0], [0]+dist, strict=True)]
    # First accepted category, 3 = no accepted proposal.
    mass = [D(0), D(0), D(0), D(1)]
    cost = disputed*co
    for kind in events:
        yes, unit = (f, cn) if kind else (t, cy)
        cost += mass[3]*unit
        first = mass[3]*yes
        mass[kind] += first
        mass[3] -= first
    return sum((q * (mass[0]*(i <= m) + (mass[1]+mass[3])*(i < m))
                for i,q in enumerate(dist)), D(0)), cost


def small():
    n = 0
    for k, m in [(0,0), (3,0), (3,1), (4,2)]:
        grouped = defaultdict(list)
        for size in range(7):
            for events in product(range(3), repeat=size):
                info = k, m, events, k + 1
                exact = natural(info, OLD, NEW)
                check = forward(info, OLD, NEW, D(0))
                require(all(abs(D(v.numerator)/v.denominator-z) < D("1e-75")
                            for v,z in zip(exact, check, strict=True)), "short stream")
                grouped[tuple(sorted(events))].append(exact)
                n += 1
        for key, entries in grouped.items():
            a, b = zip(*entries, strict=True)
            require((min(a), max(a), min(b), max(b)) ==
                    extrema((k,m,key,k+1), OLD, NEW), "order")
    return n


def info(rows, labels):
    a = b = d = 0
    events = []
    for r,y in sorted(zip(rows,labels,strict=True),key=lambda u:u[0].index):
        if r.old:
            if r.a != r.b:
                d += 1
                a += int(r.a == y)
                b += int(r.b == y)
        else:
            events.append(0 if r.merged == y else 1 if y >= 0 else 2)
    return a+b, min(a,b), events, d


def panel(infos, old, new, ppm):
    table = []
    for k,m,z,d in infos:
        variants = [sorted(z, reverse=True), z, sorted(z)]
        p, c = zip(*(forward((k,m,v,d), old, new, D(ppm)/10**6)
                     for v in variants), strict=True)
        require(min(p) == p[0] and max(p) == p[2] or
                max(p)-min(p) < D("1e-74"), "reward order")
        table.append((p, [min(c), c[1], max(c)]))
    return dict(ppm=[int(prod(p[j] for p,c in table)*10**6) for j in range(3)],
                millicalls=[int(sum(c[j] for p,c in table)*1000) for j in range(3)])


def run(path, *args):
    raw = Path(path).read_bytes()
    require(sha256(raw).hexdigest() == PIN, "pinned report")
    ref = json.loads(raw)
    short = small()
    stress = {}
    for name, groups, labels, _ in inputs(*args):
        require(digest(groups) == ref["inputs"][name], "offers")
        infos = [info(g,y) for g,y in zip(groups,labels,strict=True)]
        r = ref["panels"][name]
        require(sum(t[3] for t in infos) == r["disputes"] and
                sum(len(t[2]) for t in infos) == r["proposals"], "counts")
        for key, expected in r["methods"].items():
            if key == "sequential":
                pair = OLD, NEW
            else:
                n = int(key.split("_")[1])
                pair = (Rule(n,n,n),)*2
            observed = panel(infos, *pair, 0)
            require(observed == expected, (name,key,expected,observed))
        stress[name] = [panel(infos, OLD, NEW, rho) for rho in RHO_PPM]
        require(stress[name][-1]["ppm"] == r["methods"]["fixed_1"]["ppm"], "copy limit")
    require(set(stress) == set(ref["panels"]), "panels")
    return dict(sha256=PIN, short_streams=short, reply_strings=sum(2**n for n in
                (11,15,1,5,9,11,13)), channels=channel.cache_info().misses,
                rho_ppm=RHO_PPM, within_question=stress)


if __name__ == "__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])) + b"\n")
