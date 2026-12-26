"""Evaluator only. Rebuild the simulated access masks, never hand the roster to decide()."""
from collections import Counter
from fractions import Fraction as Q
import json
from typing import NamedTuple

from stream_owner import require
from ..option.audit import TABLE
from ..option.ordinary import candidates, charge
from ..option.planner import primary
from ..waitoffer.private_draw import critical
from .routing import K, MODES, WIDTH, bands, waiting


class Offer(NamedTuple):
    r: int
    a: int
    w: int


def population(plans):
    roster, rates = {}, {}
    for part, plan in enumerate(plans):
        xs = plan.inputs
        for group, offer, _, gains in candidates(xs, plan):
            if offer is None:
                continue
            t, q = offer
            j = max(range(t, len(xs)), key=gains.get)
            a = charge(xs, group, t, q)
            w = charge(xs, group, j, None)
            r = critical([(a[h], w[h]) for h in group])
            labels = {tuple(TABLE[h][x] for x in xs[:3]) for h in group}
            require(len(labels) == 1, "nonconstant prefix")
            key = (part, labels.pop())
            require(key not in rates, "duplicate rate")
            rates[key] = r
            for h in group:
                require((part, h) not in roster, "duplicate candidate")
                roster[part, h] = Offer(r, a[h], w[h])
    require(len(rates) == 8 and len(roster) == 80 and len(set(TABLE)) == 120,
            "wrong fixed population")
    return roster, rates


def availability(roster, ticket=None):
    def coefficient(key):
        r, _, w = roster[key]
        return Q(w, r) if ticket is None else w*int(waiting(ticket, r))
    order = sorted(roster, key=lambda k: (coefficient(k), k))
    admitted = frozenset(order[:K])
    return admitted


def predict(roster, active, ticket):
    out = Counter(wait=0, paid=0, denied=0, feedback=0, saved=0)
    for key, (r, a, w) in roster.items():
        if waiting(ticket, r):
            out.update(wait=1, denied=int(key not in active), saved=w if key in active else 0)
        else:
            out.update(paid=1, saved=a)
    out.update(feedback=len(roster)-out["denied"])
    return dict(out)


def contract(plans):
    roster, rates = population(plans)
    fixed = availability(roster)
    points = sorted(Q(w, r) for r, _, w in roster.values())
    values = sorted(Q(roster[k].w, roster[k].r) for k in fixed)
    require(values == points[:K], "not the precommitted least favorable set")
    table = []
    for lo, hi in bands(rates):
        masks = {"fixed": fixed, "reactive": availability(roster, lo)}
        row = {m: predict(roster, masks[m], lo) for m in MODES}
        table.append(dict(first=lo, stop=hi, mass=hi-lo, **row))
    expected = {m: sum(Q(x["mass"]*x[m]["saved"], WIDTH) for x in table) for m in MODES}
    fixed_mean = sum((1-Q(1, r))*a for r, a, _ in roster.values()) + sum(values)
    require(expected["fixed"] == fixed_mean == Q(56009, 630), "inconsistent reference")
    return dict(available=K, candidates=len(roster), rates=sorted(rates.values()),
                boundary=str(points[K-1]), below=sum(x < points[K-1] for x in points),
                tied=points.count(points[K-1]), bands=table,
                paid=sum(a for _, a, _ in roster.values()),
                expected={m: str(x) for m, x in expected.items()})


if __name__ == "__main__":
    print(json.dumps(contract(primary()), sort_keys=True, separators=(",", ":")))
