"""Exact-history reference for joint exponential loss with irreversible writes."""
from functools import lru_cache
from itertools import product
import math

import numpy as np

ETA = 2.
FEE = .008
COST = (1, 1, 2, 2)
LIMIT = 4
CUTS = np.array([.3, .55, .75, .9, .97, .99, .995, .999, .9999])
BITS = ((np.arange(16)[:, None] >> np.arange(4)) & 1).astype(float)
TRUTH = BITS[:10]
INPUTS = np.arange(16)


@lru_cache(None)
def trees(available=15, budget=LIMIT, costs=COST):
    choices = [()]
    for m, price in enumerate(costs):
        bit = 1 << m
        if available & bit and price <= budget:
            children = trees(available ^ bit, budget-price, costs)
            choices.extend((m, l, r) for l, r in product(children, repeat=2))
    return tuple(choices)


def scan(tree, state, costs=COST):
    """Visit observable prefixes. The stop decision is -1."""
    mask = 0
    bill = 0
    events = []
    while tree:
        m, left, right = tree
        bit = 1 << m
        if mask & bit:
            raise ValueError("repeated read")
        events.append((mask, mask & state, m))
        mask |= bit
        bill += costs[m]
        tree = right if state & bit else left
    events.append((mask, mask & state, -1))
    return events, bill


class Plans:
    def __init__(self, costs=COST, limit=LIMIT):
        if len(costs) != 4 or min(costs) <= 0 or not 0 <= limit < sum(costs):
            raise ValueError("expected positive costs and at most three purchases")
        self.costs, self.limit = costs, limit
        self.trees = trees(15, limit, costs)
        n = len(self.trees)
        self.events = []
        self.groups = np.empty((n, 4, 16), dtype=int)
        self.bills = np.empty((n, 16), dtype=int)
        self.fixed = np.ones(n, dtype=bool)
        for i, tree in enumerate(self.trees):
            visits = set()
            sequences = set()
            for w in range(16):
                path, bill = scan(tree, w, costs)
                assert bill <= limit
                self.bills[i, w] = bill
                visits.update(path)
                sequences.add(tuple(m for _, _, m in path))
                for t in range(4):
                    self.groups[i, t, w] = path[min(t+1, len(path)-1)][1]
            self.events.append(sorted(visits))
            self.fixed[i] = len(sequences) == 1

    def binned(self, prob, cuts=CUTS, include_label=False):
        """Check whether a single-valued read policy on the compressed keys exists."""
        check(prob)
        keys = {}
        for mask in range(16):
            for response in np.unique(INPUTS & mask):
                mass = prob[:, (INPUTS & mask) == response].sum(axis=1)
                if mass.sum() > 0:
                    level = int(np.searchsorted(cuts, mass.max()/mass.sum(), side="right"))
                    keys[mask, response] = (mask, level, int(mass.argmax()) if include_label else -1)
        allowed = []
        for visits in self.events:
            actions = {}
            ok = True
            for mask, answer, act in visits:
                key = keys.get((mask, answer))
                if key is not None and actions.setdefault(key, act) != act:
                    ok = False
                    break
            allowed.append(ok)
        return np.array(allowed)


def check(prob):
    if (prob.shape != (10, 16) or not np.isfinite(prob).all() or prob.min() < 0
            or abs(prob.sum()-1) > 1e-12):
        raise ValueError("invalid joint law")


def mean_response(mass, groups):
    """Aggregate adversarially weighted labels over each actual writing history."""
    n = len(groups)
    idx = groups + 16*np.arange(n*4).reshape(n, 4, 1)
    weights = np.broadcast_to(mass.sum(axis=1)[:, None], groups.shape)
    num = np.einsum("nyw,yt->ntw", mass, TRUTH)
    weight = np.bincount(idx.ravel(), weights=weights.ravel(), minlength=64*n)
    total = np.bincount(idx.ravel(), weights=num.ravel(), minlength=64*n)
    return np.divide(total, weight, out=np.full_like(total, .5), where=weight > 0)[idx]


def loss(outputs, bills):
    a = outputs
    # Expanded Brier score. TRUTH is binary.
    quadratic = np.mean(a*a, axis=1)
    cross = np.einsum("yt,ntw->nyw", TRUTH, a)/2
    return (quadratic + FEE*bills)[:, None] - cross + TRUTH.mean(axis=1)[None, :, None]


def optimize(prob, plans, deferred=False, tol=1e-12):
    """Return feasible values and valid lower bounds for every complete read tree."""
    check(prob)
    return solve_rows(np.broadcast_to(prob, (len(plans.trees), 10, 16)), plans, deferred, tol)


def solve_rows(p, plans, deferred=False, tol=1e-12):
    """One possibly distinct mixture law per read tree, for robust training."""
    if (p.shape != (len(plans.trees), 10, 16) or not np.isfinite(p).all()
            or p.min() < 0 or np.max(abs(p.sum(axis=(1, 2))-1)) > 1e-12):
        raise ValueError("invalid plan law")
    groups = plans.groups
    if deferred:
        groups = np.broadcast_to(groups[:, -1:, :], groups.shape)
    actions = mean_response(p, groups)
    neutral = actions.copy()
    for step in range(200):
        mass = np.exp(ETA*loss(actions, plans.bills))*p
        norm = mass.sum(axis=(1, 2))
        q = mass/norm[:, None, None]
        target = mean_response(q, groups)
        gaps = (q.sum(axis=1) * np.mean((actions-target)**2, axis=1)).sum(axis=1)
        if gaps.max() <= tol:
            upper = np.log(norm)/ETA
            return dict(actions=actions, upper=upper, lower=upper-gaps,
                        gap=gaps, iterations=step+1, neutral=neutral)
        actions = .5*(actions+target)
    raise ArithmeticError("unresolved continuous optimization")


def execute(tree, writes, readers, costs=COST, limit=LIMIT):
    """Every accepted read is paid and each answer is used only after its arrival."""
    key = 0
    result = []
    bought = []
    remaining = limit
    while tree:
        m, neg, pos = tree
        if m in bought or costs[m] > remaining or len(result) == 4:
            raise ValueError("invalid read plan")
        remaining -= costs[m]
        bought.append(m)
        bit = readers[m]()
        if type(bit) is not int or bit not in (0, 1):
            raise ValueError("invalid sensor bit")
        key |= bit << m
        result.append(float(writes[len(result), key]))
        tree = pos if bit else neg
    result.extend(writes[len(result):, key].tolist())
    return np.array(result), bought, limit-remaining


def deploy(plans, idx, actions, scale=64):
    """Package a causal tree as a history-indexed count table and replay all inputs."""
    table = np.full((4, 16), np.nan)
    for t, assignment in enumerate(plans.groups[idx]):
        table[t, assignment] = actions[t]
    if scale is not None:
        table = np.rint(scale*table)/scale
    replay = []
    for w in INPUTS:
        readers = [(lambda m=m: int((w >> m) & 1)) for m in range(4)]
        x, _, paid = execute(plans.trees[idx], table, readers, plans.costs, plans.limit)
        if paid != plans.bills[idx, w] or not np.isfinite(x).all():
            raise AssertionError("deployment mismatch")
        replay.append(x)
    result = np.stack(replay, axis=-1)
    expected = actions if scale is None else np.rint(actions*scale)/scale
    np.testing.assert_array_equal(result, expected)
    payload = dict(tree=plans.trees[idx],
                   rows=[[int(t), int(k), float(table[t, k])] for t, k in zip(*np.where(np.isfinite(table)))])
    return result, payload


def assess(prob, plans, idx, actions):
    check(prob)
    L = loss(actions[None], plans.bills[[idx]])[0]
    moment = np.exp(ETA*L)
    hit = (TRUTH[:, :, None] == (actions[None] >= .5)).all(axis=1)
    return dict(risk=math.log(float(np.sum(prob*moment)))/ETA,
                correct=float(np.sum(prob*hit)),
                mean_price=float(prob.sum(0) @ plans.bills[idx]),
                max_price=int(plans.bills[idx].max()))


def validation_bound(sample, plans, idx, actions, size, delta=.025):
    """One-sided conditional bound with an independent IID law sample."""
    fitted = optimize(sample, plans)
    moment = np.exp(ETA*loss(actions[None], plans.bills[[idx]])[0])
    deployed = float(np.sum(sample*moment))
    empirical_lower = math.exp(ETA*float(fitted["lower"].min()))
    radius = math.sqrt(math.log(2/delta)/(2*size))
    high = deployed + radius*float(np.ptp(moment))
    low = max(1., empirical_lower - radius*math.expm1(ETA*(1+FEE*plans.limit)))
    return dict(n=size, delta=delta, deployed_sample=math.log(deployed)/ETA,
                oracle_sample_lower=math.log(empirical_lower)/ETA, upper=math.log(high/low)/ETA)
