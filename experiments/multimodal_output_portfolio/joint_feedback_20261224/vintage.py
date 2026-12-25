"""Optimal conditioning of nonnegative observation schedules with common capital."""
from fractions import Fraction
from itertools import product
from pathlib import Path
import json
from debit import UNIT, PRICES
from verify_ewt import read, sha
from verify_spoken import require

DEN = 64
WEIGHTS = dict(capital=tuple(DEN*c for c in PRICES), shares=(DEN,)*4, effective=(63, 64, 64, 64))
LABELS = ("uniform", "one64", "one8", "half", "cyclic")
RATIO = dict(zip(LABELS, (0, 1, 8, 32, 64), strict=True))


def least(t, w):
    return [(t+l-1)//l for l in w]


def bill(q):
    return sum(v*c for v, c in zip(q, PRICES))


def optimum(weight, unit=UNIT):
    # If the observed scaled minimum singular value times DEN * unit exceeds
    # t, the integer l1 column sums must meet least(t+1, weight) in every column.
    lo, hi = 0, min(weight)*unit+1
    def fits(t):
        q = least(t, weight)
        return max(q) <= unit and bill(q) <= 15*unit
    while hi-lo > 1:
        j = (lo+hi)//2
        if fits(j):
            lo = j
        else:
            hi = j
    require(fits(lo) and not fits(hi))
    q = least(lo, weight)
    require(min(i*j for i, j in zip(weight, q)) == lo)
    continuous = min(min(weight)/Fraction(DEN),
                     Fraction(15)/sum(Fraction(c*DEN, a) for c, a in zip(PRICES, weight)))
    return dict(weight=list(weight), size=q, threshold=lo, budget=bill(q), next_budget=bill(least(hi, weight)),
                denominator=DEN*unit, continuous=[continuous.numerator, continuous.denominator])


def grid(q, r):
    # Every policy purchases one large position per date in the cyclic plan.
    def amount(i, t, k):
        numerator = q[k]*(DEN-r+4*r*((i+t)%4 == k))
        require(numerator%(4*DEN) == 0)
        return numerator//(4*DEN)
    return [[[amount(i, t, k) for k in range(4)] for t in range(4)] for i in range(4)]


def plans():
    info = {k: optimum(v) for k, v in WEIGHTS.items()}
    schedule = {k: grid(info["capital"]["size"], v) for k, v in RATIO.items()}
    schedule.update({k: grid(info[k]["size"], DEN) for k in ("shares", "effective")})
    for key, matrix in schedule.items():
        goal = info["capital" if key in RATIO else key]["size"]
        for rows in matrix:
            require(all(min(z) >= 0 for z in rows))
            require(list(map(sum, zip(*rows))) == goal and bill(goal) <= 15*UNIT)
            if key in RATIO:
                require(all(bill(row) == 15*UNIT//4 for row in rows))
        for h in range(4):
            basis = [[row[h] for row in arm] for arm in matrix]
            n = goal[h]
            r = RATIO.get(key, DEN)
            for i, j in product(range(4), repeat=2):
                entry = sum(row[i]*row[j] for row in basis)
                require(4*DEN**2*entry == n**2*(DEN**2-r*r+4*r*r*(i == j)))
    return dict(optima=info, orders=schedule, sources={k: sha(k) for k in ("vintage.py", "VINTAGE.md",
                                "debit.py", "exchange-fits.json")})


def exhaustive():
    # One pair of dates and two different prices at small resolution.
    # Exhaust all pairs of feasible plans by directly testing matrix eigenvalues.
    from itertools import combinations_with_replacement
    n = 3
    prices = (1, 2)
    cap = 5
    book = [q for q in product(range(n+1), repeat=4) if q[0]+q[2] <= n and q[1]+q[3] <= n
            and q[0]+q[2]+2*(q[1]+q[3]) <= cap]
    tested = 0
    for w in ((1, 1), (1, 2), (2, 3), (4, 3)):
        opt = max(min(w[0]*a, w[1]*b) for a, b in product(range(n+1), repeat=2)
                  if prices[0]*a+prices[1]*b <= cap)
        tight = False
        for first, second in combinations_with_replacement(book, 2):
            # The PSD condition for each M'M - opt**2 I tests the upper bound
            # without a floating eigenvalue.
            relations = []
            for h in range(2):
                a, c = first[h::2]
                b, d = second[h::2]
                x = w[h]**2*(a*a+b*b)-opt**2
                y = w[h]**2*(a*c+b*d)
                z = w[h]**2*(c*c+d*d)-opt**2
                relations.append((x > 0 and x*z > y*y, min(x, z) >= 0 and x*z >= y*y))
            require(not all(s for s, _ in relations))
            tight |= all(s for _, s in relations)
            tested += 1
        require(tight)
    return tested


if __name__ == "__main__":
    import sys
    info = plans()
    info["enumerated"] = exhaustive()
    if sys.argv[1:] == ["write"]:
        Path("vintage-plans.json").write_text(json.dumps(info, indent=2, sort_keys=True)+"\n")
    require(info == read("vintage-plans.json"))
    print(info["optima"], info["enumerated"])
