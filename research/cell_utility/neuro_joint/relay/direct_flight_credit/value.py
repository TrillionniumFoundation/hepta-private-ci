"""Exact integer marginal accounting over eight upload roles."""
from itertools import combinations, permutations
from math import factorial

from ..direct_flight.simulator import check
from .replay import ALL, COMMON

SCALE = 10_000
RATES = (0, 1, 10)
DENOM = factorial(8)*SCALE
PEERS = tuple(1 << i for i in range(8))


def value(row, base, k):
    return SCALE*(row["cheap"]-base["cheap"])-k*(row["wire"]-COMMON)


def signs(values):
    return dict(minimum=min(values), maximum=max(values), negative=sum(v < 0 for v in values),
                positive=sum(v > 0 for v in values), zero=values.count(0))


def credit(v):
    check(len(v) == 256 and v[0] == 0, "subset values")
    players, totals = [], []
    for bit in PEERS:
        marginals, num = [], 0
        for s in range(256):
            if s & bit:
                continue
            n = s.bit_count()
            weight = factorial(n)*factorial(7-n)
            change = v[s | bit]-v[s]
            marginals.append(change)
            num += weight*change
        totals.append(num)
        players.append(dict(numerator=num, last=v[ALL]-v[ALL ^ bit], first=v[bit],
                            marginal=signs(marginals)))
    check(sum(totals) == factorial(8)*v[ALL], "Shapley efficiency")
    cross = [0]*8
    for order in permutations(range(8)):
        s = 0
        for i in order:
            t = s | (1 << i)
            cross[i] += v[t]-v[s]
            s = t
    check(cross == totals, "all permutation paths")
    second = [v[s | i | j]-v[s | i]-v[s | j]+v[s] for i, j in combinations(PEERS, 2)
              for s in range(256) if not s & (i | j)]
    check(len(second) == 1792, "second differences")
    return dict(denominator=DENOM, players=players, full=v[ALL], second=signs(second),
                hindsight=max(v), maximizing=[i for i, u in enumerate(v) if u == max(v)])


def mismatch(a, b):
    return sum(x != y for x, y in zip(a, b, strict=True))


def group_difference(a, b, k):
    # Units are 1/(64*SCALE), including uniform allocation of incremental bytes.
    return signs([64*SCALE*(u-v)-k*(a["wire"]-b["wire"])
                  for u, v in zip(a["groups"], b["groups"], strict=True)])


def detail(row, frozen):
    return [row["cheap"], row["feasible"], row["scans"], row["wire"],
            mismatch(row["selected"], frozen["selected"]), row["incompatible"],
            *(sum(u > v for u, v in zip(a, b, strict=True)) for a, b in
              ((row["groups"], frozen["groups"]), (frozen["groups"], row["groups"])))]


def analyze(true, invalid, private):
    frozen, full = true[0], true[ALL]
    check(frozen["wire"] == private["wire"] == COMMON, "no additional communication")
    out = dict(scale=SCALE, fixed_calls=frozen["calls"], setup_bytes=COMMON,
               columns=["minimum", "feasible", "scans", "bytes", "changes_vs_frozen",
                        "wrong_arm_updates", "groups_won_vs_frozen", "groups_lost_vs_frozen"],
               private=detail(private, frozen), true=[detail(row, frozen) for row in true],
               invalid=[detail(row, frozen) for row in invalid], rates={})
    out["invalid_effect"] = dict(
        wrong_input=sum(r["incompatible"] > 0 for r in invalid),
        wrong_cost=sum(a["wire"] != b["wire"] for a, b in zip(true, invalid, strict=True)),
        wrong_choices=sum(a["selected"] != b["selected"] for a, b in zip(true, invalid, strict=True)),
        totals=signs([a["cheap"]-b["cheap"] for a, b in zip(true, invalid, strict=True)]))
    for k in RATES:
        values = [value(row, frozen, k) for row in true]
        actual = credit(values)
        wrong = credit([value(row, frozen, k) for row in invalid])
        local = value(private, frozen, k)
        group = group_difference(full, private, k)
        out["rates"][str(k)] = dict(actual=actual, invalid=wrong, private=local,
                                    full_vs_private=group, full_vs_frozen=group_difference(full, frozen, k))
        if k == 1:
            out["passed"] = (values[ALL] > local and group["negative"] == 0 and
                             all(p["marginal"]["minimum"] > 0 for p in actual["players"]))
    return out
