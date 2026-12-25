"""A bound and a deployable constrained plan against the real shared Q24 schedule."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
import time
import numpy as np
import torch
from scipy.optimize import linprog
from scipy.sparse import csc_matrix

from av_data import digest, dump
from filtered_data import load, BODIES, parameters
from filtered_solve import design, sources as calibration
from filtered_market import market
from resource_opt import require
from shield_oracle import Oracle, DIM, NPIECES, adaptive, capacity, rounded, export
from verify_ewt import read

SCALE = 1.e4
TOL = 1.e-7


class Supports:
    def __init__(self):
        self.cap = capacity()
        self.lines = []
        self.lower = -float("inf")
        self.error = 0.

    def add(self, x, f, g, df, dg):
        slope = np.vstack((df, dg))
        target = slope @ x-np.r_[f, g]
        price = np.vstack((np.eye(NPIECES), np.zeros((len(g), NPIECES))))
        self.lines.append((slope, target, price))

    def solve(self):
        a, h, price = (np.vstack(items) if j != 1 else np.concatenate(items)
                       for j, items in enumerate(zip(*self.lines)))
        base = np.pad(self.cap, ((0, 0), (0, NPIECES)))
        lhs = np.vstack((base, np.hstack((SCALE*a, -price))))
        rhs = np.r_[np.ones(len(base)), SCALE*h]
        obj = np.r_[np.zeros(DIM), np.ones(NPIECES)]
        sol = linprog(obj, A_ub=csc_matrix(lhs), b_ub=rhs,
                      bounds=[(0., 1.)]*DIM+[(None, None)]*NPIECES, method="highs-ds",
                      options=dict(primal_feasibility_tolerance=1.e-8, dual_feasibility_tolerance=1.e-9))
        require(sol.success, sol.message)
        # Check an independent globally valid lower support on [0,1]^120. Renormalize
        # the epigraph prices only. Feasibility cuts need nonnegative prices, no sum.
        dual = np.maximum(-sol.ineqlin.marginals, 0.)
        fee = dual[:len(base)]/SCALE
        mass = dual[len(base):].copy()
        z = price.T @ mass
        require(z.min() > 0., "dual support")
        which = price @ z
        mass /= np.where(which > 0., which, 1.)
        require(np.max(abs(price.T @ mass-1.)) < 1.e-12, "unit epigraph price")
        residual = fee @ self.cap+mass @ a
        lower = -fee.sum()-mass @ h+np.minimum(0., residual).sum()
        self.error = max(self.error, abs(lower-sol.fun/SCALE))
        require(self.error < 1.e-7, "support discrepancy")
        self.lower = max(self.lower, float(lower))
        x = sol.x[:DIM].clip(0., 1.)
        x /= max(1., (self.cap @ x).max())
        return x, self.lower


def task(name):
    m = market(ROOT, DATA, name, FIT, DESIGN)
    ref = adaptive(BOOK[name]["shared"])
    now = adaptive(BOOK[name]["adaptive"])
    oracle = Oracle(m, ref)
    start = time.monotonic()
    unconstrained = oracle.full(now)
    bundle = Supports()
    # At exact ties include the average constraints at the incumbent through the
    # gradient returned by the common deterministic tie rule.
    bundle.add(ref, *oracle(ref))
    incumbent = ref.copy()
    high = 0.
    trace = []
    assessed = set()
    def try_order(x):
        nonlocal high, incumbent
        q = rounded(x)
        if q.tobytes() in assessed:
            return
        assessed.add(q.tobytes())
        f, g = oracle(q, False)
        if g.max() <= 0. and f.sum() < high-1.e-13:
            high, incumbent = float(f.sum()), q
    x = now
    for i in range(280):
        p = oracle(x)
        bundle.add(x, *p)
        try_order(x)
        if p[0].sum() < high and i % 8 == 0:
            for a in (.999, .975, .75, .25):
                try_order(incumbent+a*(x-incumbent))
        x, lo = bundle.solve()
        trace.append([lo, high, float(p[0].sum()), float(p[1].max())])
        if i % 10 == 0:
            print(name, i, "lower/upper", lo, high, "violation", trace[-1][3], flush=True)
        require(lo < high+1.e-9, "feasible price")
        if high-lo < TOL:
            break
    best = oracle.full(incumbent)
    require(max(best["constraints"]) <= 0. and abs(best["criterion"]-high) < 1.e-12, "admissible")
    return name, dict(plan=export(incumbent), criterion=best, reference=export(ref),
               unrestricted=unconstrained, lower=lo, upper=high, width=max(high-lo, 0.),
               decision="adopt" if high < -1.e-13 else "retain", trace=trace, supports=len(bundle.lines),
               attempts=len(assessed), error=float(bundle.error), calls=oracle.calls, elapsed=time.monotonic()-start)


def sources():
    return calibration() | {k: digest(k) for k in ("SHIELD.md", "shield_fit.py", "shield_oracle.py",
                         "filtered-plans.json", "filtered-dev-scores.json")}


def solve(root):
    global ROOT, DATA, FIT, DESIGN, BOOK
    torch.set_num_threads(1)
    ROOT, DATA, FIT, DESIGN = root, load(root, "dev"), parameters(), design()
    records = read("filtered-plans.json")
    require(records["sources"] == calibration(), "prior plans")
    BOOK = records["plans"]
    info = sources()
    with ProcessPoolExecutor(3, mp_context=mp.get_context("fork")) as jobs:
        results = dict(jobs.map(task, BODIES))
    require(info == sources(), "version")
    return dict(models=results, sources=info, tolerance=TOL)


if __name__ == "__main__":
    dump(Path("shield-dev.json"), solve(Path(os.environ["GRID_ROOT"])))
