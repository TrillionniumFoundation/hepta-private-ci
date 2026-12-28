"""Nested harmonic output control. See nested.md for information and timing."""
from fractions import Fraction as F
from functools import lru_cache
import itertools
import json
import math

import numpy as np

from law_control import Model, solve
from test_law_control import P, bits, enumerate_exact, trees, work

DISCOUNT = F(29,50)


def f(x):
    return x / (DISCOUNT + (1-DISCOUNT)*x)


def worlds():
    for z, t in itertools.product(range(2), range(16)):
        freq = ((82,16,76,18), (20,84,22,73))[z]
        weight = ((12,8,12,8), (8,12,8,12))[z]
        prior = (55,45)[z]
        for i in range(4):
            prior *= freq[i] if t >> i & 1 else 100-freq[i]
        yield prior, t, weight


@lru_cache(None)
def stop(m, y):
    """Unnormalized prefix mass and conditional E[1/Y4], before time padding."""
    mass, raw = 0, F(0)
    for prior, t, weight in worlds():
        prob = prior
        for i, accuracy in enumerate((88,91,86,89)):
            prob *= 100 if not m >> i & 1 else 100-accuracy if (y ^ t) >> i & 1 else accuracy
        e = bits(t ^ y)
        units = 18 * any(e) + 6 * ((e[0]^e[2]) + (e[1]^e[3])) + work(m)
        units += sum(a*b for a,b in zip(weight,e,strict=True))
        assert 0 <= units <= 62
        raw += F(40*prob, 72-units)
        mass += prob
    return mass, raw/mass


@lru_cache(None)
def pure(tree, mask=0, y=0):
    """Return the conditional untransformed mean, transformed cost and flat risk."""
    if not tree:
        value = flat = stop(mask,y)[1]
        for _ in range(3-mask.bit_count()):
            value = f(value)
        return value, f(value), flat
    j, left, right = tree
    k, r = mask | 1 << j, y | 1 << j
    p = F(stop(k,y)[0],stop(mask,y)[0])
    a, b = pure(left,k,y), pure(right,k,r)
    value = p*a[1]+(1-p)*b[1]
    return value, f(value), p*a[2]+(1-p)*b[2]


class Table:
    squared_mmd = Model.squared_mmd

    def __init__(self, flat=False):
        values, target = enumerate_exact(True,"default")
        self.q = tuple(F(t,P) for t in target)
        self.target = np.array(self.q, dtype=float)
        self.plans = trees(0)
        self.outputs = [tuple(F(p,P) for p in values[t][1:17]) for t in self.plans]
        self.risk = [pure(t)[2 if flat else 1] for t in self.plans]
        self.rows = np.array([[v,*p,*(F(z,P) for z in values[t][17:])]
                              for t,v,p in zip(self.plans,self.risk,self.outputs,strict=True)],
                             dtype=float)

    def oracle(self, g, feedback):
        index = int((self.rows@g).argmin())
        return index, self.rows[index]


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def late(weighted, mask=0, y=0):
    """Draw at the current history only. Each lottery has zero time cost."""
    groups = {}
    for t,w in weighted:
        groups.setdefault(t[0] if t else -1, []).append((t,w))
    result = F(0)
    for j, group in groups.items():
        if j < 0:
            value = pure((),mask,y)[1]
        else:
            k, r = mask | 1 << j, y | 1 << j
            p = F(stop(k,y)[0], stop(mask,y)[0])
            x = late([(t[1],w) for t,w in group],k,y)
            z = late([(t[2],w) for t,w in group],k,r)
            value = f(p*x+(1-p)*z)
        result += sum(w for t,w in group)*value
    return result/sum(w for t,w in weighted)


def sqrt_up(x):
    """Outward rational rounding, including perfect squares."""
    n = 10**14
    return F(1+math.isqrt(x.numerator*n*n//x.denominator),n)


def gap_for_late(table, active, p, slacks, price, error):
    # A late optimum at most upper + epsilon would satisfy both inequalities.
    eps = F(4,10**9)
    delta = eps + error
    radius = sqrt_up(delta/price)
    masses = {}
    for j in (221,317):
        # Find a separating projection on the candidate active set. Check its
        # actual residual on all pure plans with exact, outward inequalities.
        x = np.linalg.lstsq(table.rows[active,1:17], np.equal(active,j),rcond=None)[0]
        b = [F(round(float(z)*10**9),10**9) for z in x]
        k = 3_200_000
        shift = max(dot(b,pi) - k*slacks[i] - int(i == j)
                    for i,pi in enumerate(table.outputs))
        floor = dot(b,p) - shift - k*delta - sqrt_up(dot(b,b))*radius
        assert floor > 0
        masses[j] = floor
    # Bound the first-stage harmonic Jensen gap for two policies sharing
    # the same first action. The total mass taking it is at most one.
    j,k = masses
    assert table.plans[j][0] == table.plans[k][0]
    a,b = (pure(table.plans[i])[0] for i in masses)
    d,r = DISCOUNT,1-DISCOUNT
    gap = d*r*masses[j]*masses[k]*(a-b)**2/((d+4*r)*(d+r*a)*(d+r*b))
    assert gap > delta
    return dict(late_excess_strictly_above=float(eps),
                required_masses={str(j):float(v) for j,v in masses.items()},
                implied_jensen_floor=float(gap))


def flat_bound(table, harmonic, p, slacks, price, error):
    """Separate every flat optimum, including tie resolutions, from nested ones."""
    # Rounded direction from a bounded LP maximizing b.p over the 849 constraints
    # b.p_i <= nested_i - 1 + flat_slack_i and |b_j| <= .02. The proof uses
    # the exact residual at this direction, independent of any LP optimizer.
    b = [F(i,10**9) for i in (
        20000000,20000000,-9939053,12189624,20000000,-14708449,12547474,14653251,
        20000000,20000000,20000000,-20000000,20000000,20000000,-20000000,-20000000)]
    shift = max(dot(b,row) - s - z for row,s,z in
                zip(table.outputs,slacks,harmonic.risk,strict=True))
    floor = dot(b,p) - shift - error - sqrt_up(dot(b,b))*sqrt_up(error/price)
    assert floor > F("1.0079035")
    return float(floor)


def exact_pair(table):
    """Check the algebraic two-plan optimum at h=.03 using rational brackets."""
    i,j = 374,221
    x = tuple(a-b for a,b in zip(table.outputs[i],table.q,strict=True))
    v = tuple(a-b for a,b in zip(table.outputs[j],table.outputs[i],strict=True))
    dz = table.risk[j]-table.risk[i]

    def direction(t):
        return [a+t*b for a,b in zip(x,v,strict=True)]

    def residual(t):
        d = direction(t)
        return dot(d,d) - F(3,100)

    lo,hi = F(0),F(1,4)
    assert dz > 0 and dot(direction(hi),v)<0 and residual(lo)>0>residual(hi)
    for _ in range(64):
        mid = (lo+hi)/2
        if residual(mid)>0:
            lo = mid
        else:
            hi = mid
    for t in (lo,hi):
        d = direction(t)
        price = -dz/(2*dot(d,v))
        base = table.risk[i]+2*price*dot(d,table.outputs[i])
        for k,row in enumerate(table.outputs):
            slack = table.risk[k]+2*price*dot(d,row)-base
            assert slack == 0 if k in (i,j) else slack >= 0
    return dict(plan_221_weight_interval=[str(lo),str(hi)],
                first_actions=[table.plans[k][0] for k in (i,j)])


def evaluate(table, cap, harmonic):
    """Use a floating-point proposal, then recheck the primal and all prices."""
    proposal = solve(table,True,float(cap),tol=1.e-12)
    weights = {e["policy"]: F(str(e["weight"])) for e in proposal["mixture"]}
    total = sum(weights.values())
    assert min(weights.values()) > 0 and abs(total-1) < F(1,10**12)
    weights = {i:w/total for i,w in weights.items()}
    p = [sum(w*table.outputs[i][j] for i,w in weights.items()) for j in range(16)]
    d = [x-y for x,y in zip(p,table.q,strict=True)]
    price = F(str(proposal["price"]))
    h = dot(d,d)
    assert price > 0 and h <= cap
    scores = [z+2*price*dot(d,row) for z,row in zip(table.risk,table.outputs,strict=True)]
    base = min(scores)
    lower = base-price*(h+cap+2*dot(d,table.q))
    upper = sum(w*table.risk[i] for i,w in weights.items())
    assert 0 <= upper-lower < F(1,10**11)
    early = sum(w*harmonic.risk[i] for i,w in weights.items())
    post = late([(table.plans[i],w) for i,w in weights.items()])
    assert post >= early
    record = dict(support={str(i):float(w) for i,w in sorted(weights.items())},
                  squared_distance=float(h),price=float(price),lower=float(lower),
                  upper=float(upper),gap=float(upper-lower),harmonic_early=float(early),
                  harmonic_late_replay=float(post),harmonic_utility=float(1/early))
    if table is harmonic:
        if cap == F(2,100):
            record["late_bound"] = gap_for_late(table,sorted(weights),p,
                                                [s-base for s in scores],price,upper-lower)
        else:
            assert post == early and all(table.plans[i] for i in weights)
            assert len({table.plans[i][0] for i in weights}) == len(weights)
    if cap == F(3,100):
        record["exact_pair"] = exact_pair(table)
    elif table is not harmonic:
        record["harmonic_floor_for_any_flat_optimum"] = flat_bound(
            table,harmonic,p,[s-base for s in scores],price,upper-lower)
    return record


def run():
    if not __debug__:
        raise RuntimeError("verification requires assertions")
    harmonic, flat = Table(), Table(flat=True)
    assert len(harmonic.plans) == 849
    # Check the maximum payoff from the unconstrained scalar recursion.
    @lru_cache(None)
    def bellman(m,y):
        best = pure((),m,y)[1]
        for j in range(4):
            k, r = m | 1 << j, y | 1 << j
            if k == m or work(k) > 4:
                continue
            p = F(stop(k,y)[0],stop(m,y)[0])
            best = min(best,f(p*bellman(k,y)+(1-p)*bellman(k,r)))
        return best
    assert bellman(0,0) == min(harmonic.risk)
    ex_early = (f(F(1))+f(F(2)))/2
    ex_late = f(F(3,2))
    assert ex_early < ex_late
    results = dict(plans=len(harmonic.plans), discount=str(DISCOUNT),
                   small=dict(early=str(ex_early),late=str(ex_late)),
                   unconstrained=float(bellman(0,0)), cases={})
    for h in (F(3,100),F(2,100)):
        pre = evaluate(harmonic,h,harmonic)
        baseline = evaluate(flat,h,harmonic)
        if h == F(2,100):
            assert pre["upper"] < 1.0078988
        results["cases"][str(h)] = dict(nested=pre,flat=baseline)
    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
