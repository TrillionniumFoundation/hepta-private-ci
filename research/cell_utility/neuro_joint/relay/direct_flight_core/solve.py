"""An LP solver only proposes certificates. Exact checks determine the result."""
from fractions import Fraction
from math import lcm
from .verify import N, BITS, FULL, ORDERS, closure, check_game, check_disjoint, verify, total, require

FEES = ("none", "absolute", "context")
RULES = ("nonnegative", "singleton", "all", "clip")


def propose(v):
    from scipy.optimize import linprog

    check_game(v)
    rows = [s for s in range(1, FULL+1) if v[s] > 0]
    if not rows:
        return dict(den=1, pay=[0]*N, dual=[])
    matrix = [[-int(bool(s & bit)) for bit in BITS] for s in rows]
    result = linprog([1]*N, A_ub=matrix, b_ub=[-v[s] for s in rows],
                     bounds=(0, None), method="highs-ds")
    require(result.success, "LP failed to propose solution")
    x = [Fraction(float(z)).limit_denominator(4096) for z in result.x]
    y = [Fraction(float(-z)).limit_denominator(4096) for z in result.ineqlin.marginals]
    scale = lcm(*(q.denominator for q in x+y))
    proof = dict(den=scale, pay=[int(q*scale) for q in x],
                 dual=[[s, int(scale*q)] for s, q in zip(rows, y, strict=True) if q])
    verify(v, proof)
    return proof


def disjoint(v):
    """Dynamic program over the set of publishers yet to be used."""
    scores, claims = [0], [[]]
    for pool in range(1, FULL+1):
        bit = pool & -pool
        value, chosen = scores[pool ^ bit], claims[pool ^ bit]
        s = pool
        while s:
            if bit & s and v[s]+scores[pool ^ s] > value:
                value = v[s]+scores[pool ^ s]
                chosen = [s]+claims[pool ^ s]
            s = (s-1) & pool
        scores.append(value)
        claims.append(chosen)
    return sorted(claims[-1])


def worst(x, demands):
    gap, minus = max((ORDERS*demands[s]-total(x, s), -s) for s in range(FULL+1))
    return [-minus, gap]


def settle(v, cash, phi):
    """Values in .0001 score units. Rule prices and subsidies use scale."""
    proof = propose(v)
    p = verify(v, proof)
    dis = disjoint(v)
    packed = check_disjoint(v, dis)
    best = closure(v)
    alone = sum(best[bit] for bit in BITS)
    require(alone <= packed <= p and best[-1] <= packed, "nested guarantees")
    scale = lcm(ORDERS, p.denominator)
    clipped = [max(z, 0) for z in phi]
    actual = cash["gross"]-cash["tool"]-cash["up"]-cash["down"]
    require(sum(phi) == ORDERS*actual, "same realized payoff")
    need = [0, scale*alone, int(scale*p), sum(clipped)*(scale//ORDERS)]
    shortfalls = [[max(0, target-(actual-cash[fee])*scale) for target in need] for fee in FEES]
    return dict(certificate=proof, packing=dis, packed=packed, fees=cash, net=actual, scale=scale, target=need,
                supplement=shortfalls, signed_worst=worst(phi, best), clip_worst=worst(clipped, best),
                negative=[i for i, z in enumerate(phi) if z < 0])
