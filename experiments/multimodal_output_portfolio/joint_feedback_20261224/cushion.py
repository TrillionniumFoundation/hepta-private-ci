"""Joint improvement of all heads under person and recording contamination."""
from dataclasses import dataclass
import numpy as np
from resource_opt import require
from switching import DIM, H, UNIT, feasible, vertex, normalize
from switching_fit import Master
from switching_market import EPS

RATES = (0., .25, 1.)
TOL = 2.e-8
DELTA = 1.e-12


def profile(change, w, groups, rho):
    nominal = w @ change
    group = np.stack([change[ids].mean(0) for ids in groups])
    exposed = (1.-rho)*nominal+rho*group.max(0)
    worst = change.max(0)
    robust = (1.-EPS)*exposed+EPS*worst
    return dict(robust=robust.tolist(), people=group[:, 0].tolist(),
                nominal=nominal.tolist(), largest_group=group.max(0).tolist(),
                worst=worst.tolist())


@dataclass
class Point:
    scores: dict
    real: np.ndarray
    support: np.ndarray

    def constraints(self, floor):
        n = 0 if floor is None else 5
        c = self.real[5:].copy() if not n else np.r_[self.real[:5]+floor, self.real[5:]]
        return c, self.support[5:] if not n else self.support

    def price(self, master, x, floor):
        c, g = self.constraints(floor)
        master.add(x, self.real[:1], c, self.support[:1], g)
        if floor is None:
            for j in range(1, 5):
                master.add(x, self.real[j:j+1], c[:0], self.support[j:j+1], g[:0])


class Pool:
    def __init__(self, market):
        self.market = market
        self.groups = market.groups
        self.w = market.w
        ref = market.orders(vertex(0))
        self.base = np.mean([t.direct(a, market.p) for t, (a, _) in zip(market.stats, ref, strict=True)], 0)
        require(abs(self.base-market.ref).max() < 1.e-8, "reference payment")
        self.call = 0

    def quotes(self, x, rho):
        self.call += 1
        m = self.market
        y, g = m.raw(x, True)
        change = y-m.ref
        info = profile(change, self.w, self.groups, rho)
        # Holding a maximizing law fixed at x gives a global affine support.
        means = np.stack([change[ids].mean(0) for ids in self.groups])
        w = np.tile(self.w[:, None], (1, 5))*((1.-rho)*(1.-EPS))
        for j, q in enumerate(means.argmax(0)):
            i = self.groups[q]
            w[i, j] += rho*(1.-EPS)/len(i)
        w[change.argmax(0), np.arange(5)] += EPS
        require(abs(w.sum(0)-1.).max() < 1.e-10 and np.max(abs((w*change).sum(0)-info["robust"])) < 1.e-10,
                "probability price")
        support = np.zeros((5+len(self.groups), H, H))
        for k, ids in enumerate(m.members):
            support[:5, k] = np.einsum("nj,nja->ja", w[ids], g[ids])
        for k, ids in enumerate(self.groups):
            np.add.at(support[5+k], m.leaf[ids], g[ids, 0]/len(ids))
        return Point(info, np.r_[info["robust"], info["people"]], support.reshape(-1, DIM))

    def read(self, x, rho, live):
        m = self.market
        if live:
            orders = m.orders(x)
            values = np.mean([t.direct(a, m.p) for t, (a, _) in zip(m.stats, orders, strict=True)], 0)
        else:
            values = m.raw(x, False)
        return profile(values-(self.base if live else m.ref), self.w, self.groups, rho)


def assess(data, floor):
    risk = data["robust"]
    ok = max(data["people"]) <= 0.
    if floor is None:
        return float(max(risk)), bool(ok)
    return float(risk[0]), bool(ok and max(risk) <= -floor)


class Envelope(Master):
    def __init__(self):
        super().__init__("adaptive")
        self.s = 1


def solve(pool, rho, start=None, limit=240):
    phase = start is not None
    floor = -start["executed"]/2. if phase else None
    master = Envelope()
    original = vertex(0)
    if phase:
        require(floor > 0., "positive floor")
        init = np.array(start["continuous"])
        base = np.array(start["q24"])/UNIT
    else:
        init = base = original
    best = init
    upper, eligible = assess(pool.read(best, rho, False), floor)
    cost, active = assess(pool.read(base, rho, True), floor)
    require(eligible and active, "first-stage base")
    incumbent = base
    steps = []
    before = pool.call
    x = init
    tangent = None
    candidates = []
    for i in range(limit):
        point = pool.quotes(x, rho)
        point.price(master, x, floor)
        val, valid = assess(point.scores, floor)
        violation = float(max(point.constraints(floor)[0]))
        if valid and val < upper:
            upper, best = val, x
        if val < upper and violation < 1.e-6:
            candidates.append((val, x))
        a = master.solve()
        if i == 0:
            tangent = master.lower
        steps.append([master.lower, upper, val, violation])
        require(master.lower <= upper+1.e-9, "lower check")
        if upper-master.lower <= TOL or abs(x-a).max() < 1.e-10:
            break
        x = a
    # Interpolate only inside the same causal flow space.
    for _, z in sorted(candidates, key=lambda v: v[0])[:3]+[(val, x)]:
        for w in (.999999, .9999, .99, .9, .5):
            t = normalize(w*z+(1.-w)*init, False)
            v, ok = assess(pool.read(t, rho, False), floor)
            if ok and v < upper:
                upper, best = v, t
    raw = pool.read(best, rho, False)
    require(upper >= master.lower-1.e-9 and feasible(best, False), "real")
    trials = []
    tested = set()
    for amount in (1., .999999, .9999, .999, .99, .9, .75, .5, .25):
        a = normalize(amount*best+(1.-amount)*init, False, UNIT)
        if a.tobytes() in tested:
            continue
        tested.add(a.tobytes())
        r = pool.read(a, rho, True)
        v, ok = assess(r, floor)
        trials.append([amount, v, ok])
        if ok and v < cost-DELTA:
            incumbent, cost = a, v
    paid = pool.read(incumbent, rho, True)
    require(assess(paid, floor) == (cost, True) and feasible(incumbent, False, 0.), "settled")
    return dict(tangent=tangent, lower=master.lower, upper=upper, real=raw, deployed=paid, executed=cost,
                before_settlement=pool.read(incumbent, rho, False), continuous=best.tolist(),
                q24=np.rint(incumbent*UNIT).astype(np.int64).tolist(), iterations=pool.call-before, trace=steps,
                trials=trials, dual_error=master.gap, floor=floor)


def procedure(pool, name):
    first = {}
    for rho in RATES:
        r = solve(pool, rho)
        first[str(rho)] = r
        print(name, rho, r["lower"], r["upper"], r["executed"], r["iterations"], flush=True)
    require(all(first[str(a)]["lower"] <= first[str(b)]["upper"]+1.e-9
                for a, b in zip(RATES, RATES[1:])), "ordered optima")
    a = first["0.25"]
    next_stage = None
    final = a
    if a["executed"] < -DELTA:
        next_stage = solve(pool, .25, a)
        final = next_stage
        print(name, "kept", final["lower"], final["upper"], final["executed"], flush=True)
    return dict(first=first, second=next_stage, q24=final["q24"], decision="adopt" if next_stage else "retain")
