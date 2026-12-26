"""Check complete rational certificates without a floating point solver."""
from fractions import Fraction
from math import factorial

N = 8
FULL = (1 << N)-1
ORDERS = factorial(N)
BITS = tuple(1 << i for i in range(N))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def total(x, mask):
    return sum(v for flag, v in zip(BITS, x, strict=True) if mask & flag)


def check_game(v):
    require(len(v) == FULL+1 and all(type(n) is int for n in v) and v[0] == 0, "game data")


def verify(v, proof):
    check_game(v)
    d, x, pairs = proof["den"], proof["pay"], proof["dual"]
    require(type(d) is int and d > 0, "common denominator")
    require(len(x) == N and all(type(a) is int and a >= 0 for a in x), "nonnegative pay")
    for s in range(1, FULL+1):
        require(total(x, s) >= d*v[s], "unfunded subset")
    prior, score, load = 0, 0, [0]*N
    for s, y in pairs:
        require(type(s) is int and prior < s <= FULL, "canonical subset")
        require(type(y) is int and y > 0, "positive dual weights")
        score += y*v[s]
        for i, flag in enumerate(BITS):
            load[i] += y*bool(s & flag)
        prior = s
    require(max(load) <= d, "overlapping load")
    require(sum(x) == score, "objectives differ")
    return Fraction(score, d)


def closure(v):
    """Best internal choice for every subset, including abstention."""
    check_game(v)
    best = list(v)
    for f in BITS:
        for s in range(FULL+1):
            if s & f:
                best[s] = max(best[s], best[s ^ f])
    return best


def check_disjoint(v, cert):
    """Independent complete partitions of the eight players, including singleton abstention."""
    check_game(v)
    used = 0
    for s in cert:
        require(type(s) is int and 1 <= s <= FULL and not s & used and v[s] > 0, "disjoint claim")
        used |= s

    def visit(i, parts):
        if i == N:
            return sum(max(0, v[s]) for s in parts)
        flag = BITS[i]
        best = visit(i+1, parts+[flag])
        for j in range(len(parts)):
            merged = parts.copy()
            merged[j] |= flag
            best = max(best, visit(i+1, merged))
        return best

    cost = sum(v[s] for s in cert)
    require(cost == visit(0, []), "disjoint maximum")
    return cost


def shapley(v):
    """Integer numerators. Only for the actual v with full payoff v[N]."""
    check_game(v)
    out = []
    for flag in BITS:
        s = 0
        for mask in range(FULL+1):
            if not mask & flag:
                k = mask.bit_count()
                s += (v[mask | flag]-v[mask])*factorial(k)*factorial(N-1-k)
        out.append(s)
    require(sum(out) == ORDERS*v[-1], "efficiency")
    return out
