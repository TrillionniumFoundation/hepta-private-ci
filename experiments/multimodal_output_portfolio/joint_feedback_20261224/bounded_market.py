"""Fit stopped controls under the matched bounded-slope criterion using a direct prefix Jacobian."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import json
import multiprocessing as mp
import os
import time
import numpy as np

from av_data import digest, dump
from bounded_risk import curve, ce, PRIMARY
from debit import PRICES
from rebalance_domain import MODES, Domain
from rebalance_fit import BODIES, incumbent, optimize, TOL, sources as original
from rebalance_price import get, INCREMENT, Market
from resource_opt import require

KINDS = ("neural", *MODES)


class Matched(Market):
    def __init__(self, data, ratio=PRIMARY):
        super().__init__(data)
        self.ratio = ratio
        self.gram = self.low+self.low.swapaxes(-1, -2)+np.eye(4)*self.diagonal[..., None]
        self.prefix = np.tri(4)

    def value(self, table, gradient=True, fixed=None):
        # Explicit maps over all four possible deadlines, retaining the shared vote cell.
        code = table[self.leaf]
        increment = code[:, None, :, :4]+code[:, None, :, 4:5]*self.gamma
        a = increment.swapaxes(-2, -1)[:, :, :, None, :]*self.prefix
        direction = np.einsum("nsmij,nsmtj->nsmti", self.gram, a)
        tilt = self.cross[:, :, :, None]
        err = self.initial[..., None]+((direction+2.*tilt)*a).sum(-1)
        i = self.law.parent
        correction = np.cumsum(self.correction*increment[i], axis=2)
        losses = err.swapaxes(-2, -1)[i]+self.offset+correction
        peak = losses.max(3)
        fee = np.cumsum((increment @ PRICES)/16.+INCREMENT*code[:, None, :, 5], 2)/256.
        y = 1.-losses.sum(3)/8.-peak/2.-fee[i]
        m, slope, _ = curve(y, self.at, self.ratio)
        cost = m.mean((1, 2))
        if not gradient:
            return cost, y
        if fixed is not None:
            bound, price = dict(value=self.law.expected(cost, fixed)), fixed
        else:
            bound, price = self.law.maximize(cost)
        weights = self.w*price
        leaf = np.bincount(self.members, cost*weights, minlength=16)
        seed = weights[:, None, None]*slope/(4*a.shape[1])
        worst = losses == peak[..., None]
        h = seed[..., None]*(.125+.5*worst/worst.sum(3, keepdims=True))
        # Contract atom weights before multiplying the conditional-estimate derivative.
        def group(x):
            return np.add.reduceat(x, self.law.origin, axis=0)
        ds = np.einsum("nst,ti->nsi", group(seed), self.prefix)/256.
        g = np.einsum("nstm,nsmti,ti->nsim", group(h), 2.*(tilt+direction), self.prefix)
        g += group(np.einsum("cstm,ti->csim", h, self.prefix)*self.correction)
        g += ds[..., None]*np.array(PRICES)/16.
        by = np.concatenate((g.sum(1), (g*self.gamma).sum((1, 3))[..., None],
                            (ds.sum(1)*INCREMENT)[..., None]), axis=2)
        derivative = np.zeros_like(table)
        np.add.at(derivative, self.leaf, by)
        require(abs(leaf.sum()-bound["value"]) < 1.e-10 and np.isfinite(derivative).all(), "slope")
        return leaf, derivative, bound, price


def sources():
    return original() | {k: digest(k) for k in ("BOUNDED.md", "bounded_risk.py", "bounded_market.py",
                                             "test_bounded.py", "rebalance-freeze.json")}


def task(job):
    body, kind = job
    name = body+"_"+kind
    m = Matched(get(ROOT, "cal", body))
    start = time.monotonic()
    if kind == "neural":
        domain, x, lo, hi, meta = incumbent(m)
    else:
        domain, x, lo, hi, meta = optimize(m, kind, name)
    lo, hi = min(lo, hi), max(lo, hi)
    require(hi-lo <= TOL, "price bounds")
    record = dict(**meta, lower=lo, upper=hi, mean=m.mean, ce=[ce(v, m.mean, PRIMARY) for v in (hi, lo)],
                  mode=domain.mode, x=x.reshape(-1, 6).tolist(), seconds=time.monotonic()-start)
    print(name, record["ce"], flush=True)
    return body, kind, record


def run(root):
    global ROOT
    ROOT = root
    result = {b: {} for b in BODIES}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for b, k, row in pool.map(task, product(BODIES, KINDS)):
            result[b][k] = row
    for book in result.values():
        for a, b in (("adaptive", "neural"), ("adaptive", "initial"), ("initial", "shared")):
            require(book[a]["lower"] <= book[b]["upper"]+1.e-10, "inclusion")
    return dict(models=result, sources=sources(), ratio=PRIMARY)


def frozen():
    d = json.loads(Path("bounded-freeze.json").read_bytes())
    require(d["sources"] == sources() and d["ratio"] == PRIMARY, "bounded control")
    return d["models"]


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("bounded-freeze.json"), run(Path(os.environ["AV_CACHE"])))
