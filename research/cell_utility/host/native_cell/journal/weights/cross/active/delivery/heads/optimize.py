"""Reoptimize the inquiry policy with a path-dependent terminal constraint."""
from collections import Counter
from functools import lru_cache
from time import perf_counter_ns as clock
from typing import NamedTuple

from ...action import Price
from ...tree import answer, members
from ..prices import Reuse, objective
from .classes import MIX, KINDS, Catalogue, Registry


class Relaxation(Reuse):
    def __init__(self, n, level):
        super().__init__(n)
        self.level = level
        self.pool = Registry(self)

    def _loss(self, state):
        return self.pool.lower(state, self.level)


class Plan(NamedTuple):
    value: Price
    query: int | None
    head: object
    method: int | None
    children: tuple


def combine(a, b, left, right):
    return Price(left.errors+right.errors, left.reads+right.reads+a.bit_count()+2*b.bit_count(),
                 left.demos+right.demos+a.bit_count()+b.bit_count())


class Search:
    def __init__(self, engine, depth, price):
        self.engine = engine
        self.depth = depth
        self.price = price
        self.meter = Counter()
        self.fit = lru_cache(maxsize=None)(self._fit)

    def bound(self, s, depth):
        return self.engine.cost(self.engine.canonical(s), depth, self.price)

    def _fit(self, s, support):
        """Keep support x. Its response is identical for all members of s."""
        g = self.engine
        depth = self.depth-support.bit_count()
        if depth < 0:
            raise ValueError("depth")
        self.meter.update(visited=1)
        key = lambda x: objective(x, self.price)
        stop = Price(g.loss(g.canonical(s)), 0, 0)
        candidates = [(key(stop), -1, stop)]
        if depth and not stop.errors:
            # A relaxed zero can still violate support. Stop early only with
            # a valid terminal head, otherwise retain all legal splits.
            choice = g.pool.choose(s, support, g.level)
            if choice[0] == 0:
                return Plan(stop, None, choice[1], choice[2], ())
        if depth:
            for query in g.menu:
                a, b = g.split(s, query)
                if a and b:
                    v = combine(a, b, self.bound(a, depth-1), self.bound(b, depth-1))
                    candidates.append((key(v), query, v))
        candidates.sort()
        best = None
        for optimistic, q, relaxed in candidates:
            if best is not None and optimistic >= key(best.value):
                break
            if q == -1:
                loss, head, kind = g.pool.choose(s, support, g.level)
                candidate = Plan(Price(loss, 0, 0), None, head, kind, ())
            else:
                a, b = g.split(s, q)
                updated = support | (1 << q)
                if updated == support:
                    raise ValueError("duplicate")
                left = self.fit(a, updated)
                partial = combine(a, b, left.value, self.bound(b, depth-1))
                if best is not None and key(partial) >= key(best.value):
                    continue
                right = self.fit(b, updated)
                candidate = Plan(combine(a, b, left.value, right.value), q, None, None,
                                 (left, right))
            if key(candidate.value) < key(relaxed):
                raise ValueError("invalid lower bound")
            if best is None or key(candidate.value) < key(best.value):
                best = candidate
        if best is None:
            raise ValueError("no model")
        self.meter.update(gap=int(key(best.value) > candidates[0][0]))
        return best

    def optimize(self):
        g = self.engine
        start = clock()
        lower = self.bound(g.universe, self.depth)
        t = clock()
        plan = self.fit(g.universe, 0)
        if objective(plan.value, self.price) < objective(lower, self.price):
            raise ValueError("global lower bound")
        return plan, dict(lower=lower._asdict(), achieved=plan.value._asdict(),
                          relaxation_ns=t-start, solve_ns=clock()-t, search=dict(self.meter))


def verify(engine, plan):
    """Verify in original coordinates per input and world with no symmetry reuse."""
    agenda = [(engine.universe, plan, ())]
    charge = Counter()
    used = Counter()
    for_mask = 0
    while agenda:
        state, node, path = agenda.pop()
        if node.query is not None:
            if node.query not in engine.menu or node.query in dict(path):
                raise ValueError("bad path")
            for value, child in enumerate(engine.split(state, node.query)):
                if not child:
                    raise ValueError("empty branch")
                agenda.append((child, node.children[value], path+((node.query, value),)))
            continue
        if state & for_mask or any(node.head.predict(x) != bit for x, bit in path):
            raise ValueError("incompatible leaf")
        for_mask |= state
        size = state.bit_count()
        cost = sum(1+b for _, b in path)
        loss = sum(node.head.predict(x) != answer(engine.hypotheses[i], x)
                   for i in members(state) for x in engine.targets)
        if loss != node.value.errors:
            raise ValueError("incorrect model objective")
        used[KINDS[node.method]] += size
        strict, _, _ = engine.pool.votes(state)
        hit = all(node.head.predict(x) == ((strict >> x) & 1) for x in engine.targets)
        charge.update(leaves=1, worlds=size, reads=size*cost, demos=size*len(path),
                      errors=loss, matches=hit*size)
    if for_mask != engine.universe or tuple(plan.value) != tuple(
            charge[k] for k in ("errors", "reads", "demos")):
        raise ValueError("incomplete cover")
    return dict(audit=charge, methods=used)


def inspect_fixed(engine, depth, h):
    # The previous unrestricted tree. Only change the output classes.
    price, _, leaves = engine.tree(depth, h)
    summary = {}
    for level, name in enumerate(KINDS):
        counters = Counter()
        for state, path in leaves:
            support = sum(1 << x for x, _ in path)
            loss = engine.pool.choose(state, support, level)[0]
            exact = engine.pool.choose(state, support, level, strict=True) is not None
            counters.update(loss=loss, strict=state.bit_count()*int(exact),
                            free=state.bit_count()*int(loss == engine.direct_loss(state)))
        summary[name] = dict(counters)
    return dict(unrestricted=price._asdict(), restrictions=summary)


def schedule():
    plans, report, fixed = {}, {}, {}
    for kind, name in enumerate(KINDS):
        start = clock()
        engine = Relaxation(6, kind)
        if kind == MIX:
            engine.pool.catalogue = Catalogue(6)
        prep = clock()-start
        for p, label in [((1, 1), "price"), ((1, 0), "action")]:
            key = label+"_"+name
            search = Search(engine, 7, p)
            plan, stats = search.optimize()
            stats.update(verify(engine, plan))
            stats["prep_ns"] = prep if label == "price" else 0
            report[key] = stats
            plans[key] = plan
            search.fit.cache_clear()
        if kind == MIX:
            fixed = {label: inspect_fixed(engine, 7, h) for h, label in
                     ((1, "price"), (None, "action"))}
        engine.cost.cache_clear()
        engine.pool.risk.cache_clear()
        engine.pool.catalogue = None
    return plans, report, fixed
