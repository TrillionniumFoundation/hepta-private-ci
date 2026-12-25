"""Outer supports and dynamic lower prices for mixtures selected with public histories."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
from pathlib import Path
import time

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csc_matrix
import torch

from av_data import dump, digest
from exchange_fit import saved
from filtered_data import load
from resource_opt import require
from switching import DIM, H, UNIT, vertex, linear, equalities, normalize, feasible
from switching_market import build, EPS

SCALE = 10000.
TOL = 2.e-8
MODES = ("shared", "adaptive", "protected")
BODIES = ("centered", "leak", "gru")


class Master:
    def __init__(self, mode):
        self.shared = mode == "shared"
        self.tests = mode == "protected"
        self.s = H+int(self.tests)
        self.eq, self.rhs = equalities(self.shared)
        self.cuts = []
        self.lower = -np.inf
        self.gap = 0.

    def add(self, x, p, c, derivative, support):
        a = np.vstack((derivative, support)).reshape(-1, H, H)
        # Subtract a constant on each simplex to avoid cancellation in steep observations.
        a = (a-a.mean(2, keepdims=True)).reshape(-1, DIM)
        right = a @ x-np.r_[p, c]
        price = np.vstack((np.eye(self.s), np.zeros((len(c), self.s))))
        self.cuts.append((a, right, price))

    def solve(self):
        lhs, rhs, fee = (np.concatenate(z, 0) for z in zip(*self.cuts))
        eq = np.pad(self.eq, ((0, 0), (0, self.s)))
        poly = csc_matrix(np.hstack((SCALE*lhs, -fee)))
        proposal = linprog(np.r_[np.zeros(DIM), np.ones(self.s)], A_eq=eq, b_eq=self.rhs,
                    A_ub=poly, b_ub=SCALE*rhs, method="highs-ds",
                    bounds=[(0., None)]*DIM+[(None, None)]*self.s,
                    options=dict(primal_feasibility_tolerance=1.e-8, dual_feasibility_tolerance=1.e-9))
        require(proposal.success, proposal.message)
        w = np.maximum(-proposal.ineqlin.marginals, 0.)
        total = fee.T @ w
        require(total.min() > 0., "loss envelopes")
        n = fee @ total
        w /= np.where(n > 0., n, 1.)
        require(abs(fee.T @ w-1.).max() < 1.e-12, "dual normalization")
        # Discard all equality and column-bound multipliers. Solve the actual linear
        # control problem on the history tree with the residual prices.
        v = linear(w @ lhs, self.shared)-w @ rhs
        self.gap = max(self.gap, float(abs(v-proposal.fun/SCALE)))
        require(self.gap < 1.e-7, "dual replay")
        self.lower = max(self.lower, float(v))
        return normalize(proposal.x[:DIM], self.shared)


def metric(r, protect):
    if not protect:
        return r["nominal"][0], True
    return r["robust"][0], max(r["robust"][1:]+r["people"]) <= 0.


def solve(m, mode, body, limit=200):
    master = Master(mode)
    protected = master.tests
    start = time.monotonic()
    incumbent = vertex(0)
    best, upper = incumbent.copy(), 0.
    master.add(incumbent, *m(incumbent, protected))
    x = vertex(7)
    trace, sources = [], []
    last = np.inf
    for i in range(limit):
        p, c, a, b = m(x, protected)
        val = float(p.sum())
        slack = float(c.max()) if len(c) else 0.
        master.add(x, p, c, a, b)
        if val < upper and slack <= 0.:
            upper, best = val, x
        if val < upper and slack < 1.e-7 and i % 3 == 1:
            sources.append((val, x))
        before = x
        x = master.solve()
        require(master.lower <= upper+1.e-9, "support")
        trace.append([master.lower, upper, val, slack])
        if i % 15 == 0:
            print(body, mode, i, master.lower, upper, val, slack, flush=True)
        if upper-master.lower <= TOL:
            break
        if abs(master.lower-last) < 1.e-12 and np.max(abs(before-x)) < 1.e-9:
            break
        last = master.lower
    # Try a limited contraction toward an actually feasible point when a head
    # is active at the LP optimum. Never use a tolerance to adopt an update.
    front = sorted([*sources, (val, before)], key=lambda z: z[0])
    if protected:
        for _, y in front[:4]+[(val, before)]:
            for lam in (1., .999999, .9999, .999, .99, .9, .5):
                z = normalize(lam*y+(1.-lam)*incumbent, master.shared)
                candidate = m.describe(m.raw(z, False))
                f, valid = metric(candidate, True)
                if valid and f < upper:
                    upper, best = f, z
    raw = m.describe(m.raw(best, False))
    objective, okay = metric(raw, protected)
    require(okay and abs(objective-upper) <= 1.e-10 and feasible(best, master.shared), "primal")
    results = []
    chosen = incumbent
    cost = 0.
    used = set()
    deployments = [best]
    if protected:
        deployments.extend(lam*best+(1.-lam)*incumbent for lam in (.999999, .99999, .9999, .999, .99, .9, .5))
    for real in deployments:
        action = normalize(real, master.shared, UNIT)
        key = action.tobytes()
        if key in used:
            continue
        used.add(key)
        deployment = m.deployed(action)
        v, valid = metric(deployment, protected)
        results.append(dict(value=v, valid=bool(valid), violations=deployment["robust"][1:]+deployment["people"]))
        if valid and v < cost-1.e-12:
            chosen, cost = action, v
    actual = m.deployed(chosen)
    real_at_units = m.describe(m.raw(chosen, False))
    require(cost >= master.lower-1.e-5 and metric(actual, protected)[1], "debit")
    print("result", body, mode, master.lower, upper, cost, flush=True)
    return dict(lower=master.lower, upper=upper, value=cost, dual_error=master.gap,
                continuous=best.tolist(), q24=np.rint(chosen*UNIT).astype(np.int64).tolist(),
                raw=raw, actual=actual, before_settlement=real_at_units, trial=results,
                trace=trace, seconds=time.monotonic()-start)


def sources():
    return {k: digest(k) for k in ("SWITCHING.md", "switching.py", "switching_fit.py", "switching_market.py",
           "test_switching.py", "exchange-fits.json", "exchange-dev-scores.json", "exchange-dev-margins.json",
           "exchange_fit.py", "exchange.py", "filtered_data.py", "spoken-dev-panel.json", "bounded_risk.py")}


def job(body):
    path = ROOT/"exchanges"/f"gates-{body}.json"
    model = build(ROOT, PANEL, FIT, body)
    result = {}
    for i, key in enumerate(("disabled", "enabled")):
        plan = vertex(7*i)
        original = model.raw(plan, False)
        direct = model.deployed(plan)
        require(abs(np.array(direct["nominal"])-np.array(model.describe(original)["nominal"])).max()
                < 1.e-10, "two responses")
        result[key] = direct
    for mode in MODES:
        result[mode] = solve(model, mode, body)
    dump(path, dict(sources=STAMP, result=result))
    return body, result


def train(root):
    global PANEL, ROOT, FIT, STAMP
    ROOT, STAMP = root, sources()
    torch.set_num_threads(1)
    FIT = saved()
    PANEL = load(root, "dev")
    with ProcessPoolExecutor(3, mp_context=mp.get_context("fork")) as pool:
        output = dict(pool.map(job, BODIES))
    require(STAMP == sources(), "same problem")
    return dict(sources=STAMP, schedules=output, tolerance=TOL, eps=EPS, n=len(PANEL["ids"]))


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("switching-plans.json"), train(Path(os.environ["GRID_ROOT"])))
