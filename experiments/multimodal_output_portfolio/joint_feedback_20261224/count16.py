"""Reachable bounded logits, exactly rounded counts and finite policy improvement."""
from fractions import Fraction as F
from itertools import combinations, permutations
from math import exp, factorial, fsum, log
import numpy as np

from saved import charge, check
from analyze import TRAIN, COST


def family():
    all_rows = []
    for p in combinations(range(1, 16), 4):
        v = tuple(b-a for a, b in zip((0,)+p, p+(16,)))
        if max(v) <= 10 and sorted(v) != [1, 1, 1, 3, 10]:
            all_rows.append(v)
    return tuple(all_rows)


ALL = family()
EXTREME = tuple(sorted(set(permutations((10, 2, 2, 1, 1))) |
                       set(permutations((9, 4, 1, 1, 1)))))


def invert(row):
    """Choose interior quotas and center log probabilities to minimize maximum absolute logit."""
    k = np.array(row, dtype=np.float64)-1
    z = int(sum(k == 0))
    a = .39 if z == 3 else .45
    q = np.where(k == 0, a, k-z*a/(5-z))
    check(min(q) > 0 and abs(sum(q)-11) < 1e-13 and np.ptp(q-k) <= .976, "residual")
    t = np.log(q)
    y = np.arctanh((t-(t.min()+t.max())/2)/1.5)
    check(max(abs(y)) < 4, "actor box")
    return y.astype("<f4")


def weights(first, second):
    u, v = invert(first).astype(np.float64), invert(second).astype(np.float64)
    w = np.zeros((5, 22), dtype="<f4")
    # Split a large difference symmetrically across bias and two mask-independent columns.
    # At remaining=2 the budget is (1,0), at remaining=1 it is (.5,.5).
    c = v
    b = c.astype("<f4")
    w[:, 16] = u-c
    w[:, 17] = 2*v-u-c
    check(max(np.max(abs(b)), np.max(abs(w))) <= 4, "two-budget actor box")
    return w, b


def masses(controllers):
    r = controllers[0]
    out = {0: r[4]/16}
    for i in range(1, 9):
        c = controllers[i]
        p = r[(i-1)//2]/32
        out[i] = p*c[4]/16
        for k in range(8):
            out[8*i+1+k] = p*c[k//2]/32
    check(fsum(out.values()) == 1, "paired policy mass")
    return out


def fixed(pair):
    return masses([pair[0]]+[pair[1]]*8)


def empirical_matrix(trees, cases, price=F(1)):
    # Every entry is 4 times the sum of conditional partitions. Emit ignores column.
    # Taylor remainder <= 3/33! for |x|<=1. Convert each leaf to a lower and upper integer.
    unit = 10**30
    err = F(3, factorial(33))
    lower, upper = [0]*73, [0]*73
    for case in cases:
        for i, r in enumerate(trees[case]):
            x = price*charge(i) - r["gross"][case]
            check(-1 <= x <= 1, "Taylor range")
            t = F(1)
            for j in range(32, 0, -1):
                t = 1+x*t/j
            lower[i] += ((t-err)*unit)//1
            upper[i] += -(((-t-err)*unit)//1)

    def matrix(z):
        result = [[4*z[0]]*5 for _ in range(5)]
        for a in range(4):
            children = (2*a+1, 2*a+2)
            result[a][4] = 2*sum(z[i] for i in children)
            for b in range(4):
                result[a][b] = sum(z[8*i+1+2*b+s] for i in children for s in (0,1))
        return np.array(result, dtype=object)
    return matrix(lower), matrix(upper), unit*1024*len(cases)


def solve(trees, cases=TRAIN):
    lo, hi, unit = empirical_matrix(trees, cases)
    vv = np.array(EXTREME, dtype=object)
    aa = np.array(ALL, dtype=object)
    intervals = [(vv @ m @ vv.T, ((aa @ m)*aa).sum(axis=1)) for m in (lo, hi)]
    full = np.asarray(aa, float) @ (np.asarray(lo, float)/unit) @ np.asarray(aa, float).T

    def checked_min(j):
        low, up = (iv[j].ravel() for iv in intervals)
        ix = min(range(len(up)), key=up.__getitem__)
        gap = min(v for k, v in enumerate(low) if k != ix) - up[ix]
        check(gap > 0, "unresolved ranking")
        pair = ([EXTREME[ix//len(vv)], EXTREME[ix%len(vv)]] if j == 0
                else [ALL[ix], ALL[ix]])
        recheck = float(np.min(full if j == 0 else full.diagonal()))
        check(abs(recheck-up[ix]/unit) < 2e-14, "exhaustive scan agreement")
        return dict(pair=pair, pooled=-log(up[ix]/unit), gap_partition_lower_units=str(gap),
                    scale=str(unit), count=int(len(up)))
    return dict(two=checked_min(0), shared=checked_min(1), all_pairs=full.size)


def best_local(z):
    # Sort and apply the two extremal shapes. The input order is E64, stop last.
    idx = sorted(range(5), key=z.__getitem__)
    v = [1]*5
    v[idx[0]], v[idx[1]], v[idx[2]] = ((10,2,2) if z[idx[0]]+z[idx[2]] <= 2*z[idx[1]]
                                        else (9,4,1))
    return tuple(v)


def informed(tree, case, price=1.):
    value = [exp(price*COST[i]-float(r["gross"][case])) for i, r in enumerate(tree)]
    policy = [None]*9
    for i in reversed(range(9)):
        z = [(value[8*i+1+2*m]+value[8*i+2+2*m])/2 for m in range(4)]+[value[i]]
        policy[i] = best_local(z)
        value[i] = fsum(p*x for p, x in zip(policy[i], z))/16
    return -log(value[0]), masses(policy)
