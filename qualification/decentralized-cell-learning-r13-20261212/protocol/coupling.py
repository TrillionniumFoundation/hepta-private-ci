"""First-passage under conditional binary marginal bounds, entirely rational."""
from fractions import Fraction as F
from functools import lru_cache

P, Q, Z, STEP = F(1, 5), F(13, 20), F(7, 4), 2


def pair(x):
    return {"num": x.numerator, "den": x.denominator}


def vertices(p, q):
    if not (0 < p < q < 1):
        raise ValueError("Require 0 < p < q < 1")
    return max(p+q-1, F(0)), p


def joint(p, q, t):
    return [(x, y, w) for x, y, w in (
        (0, 0, 1-p-q+t), (1, 0, p-t), (0, 1, q-t), (1, 1, t)) if w]


def infinite(p, q, gap, interior=True):
    low, _ = vertices(p, q)
    r = (p-low)/(q-low)
    if gap <= 0:
        return F(1)
    if not interior:
        return r**gap
    return p*r**(gap-1)/(q-(q-p)*r)


def bellman(p, q, gap, horizon, interior=True, fixed=None):
    choices = vertices(p, q) if fixed is None else (fixed,)
    @lru_cache(None)
    def hit(d, n):
        if d <= 0:
            return F(1)
        if n == 0:
            return F(0)
        return max(sum(prob*(1 if interior and x >= d else hit(d-x+y, n-1))
                       for x, y, prob in joint(p,q,t)) for t in choices)
    return hit(gap, horizon)


def moment(p, q, z, step):
    r = z**step
    direct = [sum(prob * r**(x-y) for x,y,prob in joint(p,q,t)) for t in vertices(p,q)]
    assert direct[0] == max(direct)
    cs = (1-p+p*r*r)*(1-q+q/(r*r))
    return {"worst": str(direct[0]), "cs_squared": str(cs),
            "independent": str((1-p+p*r)*(1-q+q/r))}


def model(mode):
    # A declared finite research input for the upstream accounting checker.
    # Adverse and entry costs are combined on a single abstract axis here.
    def action(i, t):
        return {"id": str(i), "branches": [
            {"a": STEP*x, "e": 0, "j": STEP*y, "p": pair(prob), "next": "s"}
            for x,y,prob in joint(P, Q, t)]}
    return {"schema": "pon-joint-production-tail-v1",
            "law_scope": "declared-finite-model-unconditioned",
            "coverage": "all-declared-state-actions-only", "mode": mode,
            "z": pair(Z), "initial_state": "s", "states": [{
                "id": "s", "potential": pair(F(1)),
                "actions": [action(i,t) for i,t in enumerate(vertices(P,Q))]}]}


def study():
    count = 0
    for j in range(1,10):
        for k in range(j+1,10):
            p, q = F(j,10), F(k,10)
            for d in range(1,13):
                for interior in (False, True):
                    vals = []
                    for t in vertices(p,q):
                        vals.append(sum(w*(1 if interior and x >= d else
                                           infinite(p,q,d-x+y,interior))
                                        for x,y,w in joint(p,q,t)))
                    assert max(vals) == infinite(p,q,d,interior)
                    assert vals[int(interior and d == 1)] == max(vals)
                    count += 1
    small = []
    p, q = P, Q
    for gap, horizon in [(1,2), (2,8), (7,32), (7,128)]:
        old = bellman(p,q,gap,horizon,False)
        adaptive = bellman(p,q,gap,horizon)
        fixed = [bellman(p,q,gap,horizon,True,t) for t in vertices(p,q)]
        assert old <= adaptive <= infinite(p,q,gap)
        assert old <= infinite(p,q,gap,False) and max(fixed) <= adaptive
        small.append({"gap_units": gap, "horizon": horizon,
                      "endpoint": str(old), "inside": str(adaptive),
                      "always_low": str(fixed[0]), "always_high": str(fixed[1]),
                      "inside_limit": str(infinite(p,q,gap)),
                      "endpoint_limit": str(infinite(p,q,gap,False))})
    rate = moment(p,q,Z,STEP)
    assert F(rate["worst"]) < 1 and F(rate["cs_squared"]) > 1
    return dict(p=str(p), q=str(q), z=str(Z), step=STEP, checks=count,
                moment=rate, risk=small)


def lifetime():
    """Countable predictable allocation for a hypothetical shared law."""
    eps = F(1,10_000)
    spent = F(0)
    rows = []
    d = 1
    for k in range(1,10_001):
        allocation = eps/(k*(k+1))
        while infinite(P,Q,d) > allocation:
            d += 1
        risk = infinite(P,Q,d)
        assert risk <= allocation < infinite(P,Q,d-1)
        spent += risk
        assert spent <= eps*k/(k+1)
        if k in (1,2,10,100,1000,10000):
            rows.append(dict(registration=k, gap_units=d, gap_credit=d*STEP,
                             allocation=str(allocation), conditional_bound=str(risk)))
    return dict(illustrative_budget=str(eps), first_10000_spent=str(spent),
                sampled_thresholds=rows)
