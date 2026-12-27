"""Certified supporting-plane enumeration with a different filtered endowment at every stop."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
import time

import numpy as np
import torch

from av_data import digest, dump
from debit import UNIT
from exit_tree import POLICY
from filtered_data import parameters, ALL, SIMPLE, load, sources as data_sources
from filtered_market import market, root
from rebalance_domain import Domain
from rebalance_master import Master
from resource_opt import require
from verify_ewt import read

TOL = 1.e-8
PATH = np.arange(16)
METHODS = ("shared", "initial", "adaptive", "neutral")


def sources():
    return {k: digest(k) for k in ("FILTERED.md", "filtered_data.py", "filtered_market.py",
          "filtered_solve.py", "filtered-train.json", "syntax-fits.json", "spoken-dev-panel.json",
          "rebalance_master.py", "rebalance_domain.py", "rebalance_price.py", "exit_tree.py",
          "debit.py", "dates_opt.py", "bounded_risk.py")}


def ends(table):
    return np.rint(table[..., 5].sum(1)).astype(int)-1


class Calendar(Master):
    def cut(self, x, value, grad):
        if not self.slopes:
            self.reference = value[:, 0].copy()
        plane = np.stack([self.domain.pack(grad[:, t]) for t in range(4)], 1)
        self.slopes.append(plane)
        self.intercepts.append(value-plane @ x)
        last = ends(self.domain.validate(x))
        self.candidate(x, value[PATH, last], 0.)

    def price(self):
        x = self.best.copy()
        lower = 0.
        count = 0
        slopes = np.stack(self.slopes)
        intercepts = np.stack(self.intercepts)
        for i, (mask, menu) in enumerate(self.groups):
            r = self.reference[mask]
            for branch in menu:
                if branch.bound >= self.upper[i]-1.e-11:
                    continue
                # Fix the stopping tree first. Across supporting planes the same stop must be priced.
                last = (branch.ids >= 0).sum(1)-1
                s = slopes[:, PATH[mask], last]
                offset = intercepts[:, PATH[mask], last]
                self.error = max(self.error, branch.solve(s, offset, r))
                self.calls += 1
                count += 1
            chosen = min(menu, key=lambda v: v.bound)
            lower += chosen.bound
            if chosen.bound < self.upper[i]-1.e-11:
                x.reshape(-1, 6)[np.unique(self.domain.address[mask])] = 0.
                chosen.apply(x)
        x[4::6] = 0.  # No virtual order. A positive legacy fraction only reduces the feasible set.
        upper = self.upper.sum()
        require(lower <= upper+1.e-9, "support bounds")
        return self.domain.recover(x), float(lower), float(upper), count


def evaluate(m, d, x, kind):
    table = d.validate(x)
    value, _ = m.planes(table, kind)
    return float(value[PATH, ends(table)].sum())


def record(m, d, x, kind, lo, hi, meta):
    require((x[4::6] == 0.).all(), "no legacy")
    actual = evaluate(m, d, x, kind)
    require(abs(hi-actual) <= 2.e-10 and lo-actual <= 2.e-10 and hi-lo < TOL, "reprice")
    integer = x.reshape(-1, 6).copy()
    integer[:, :4] = np.floor(integer[:, :4]*UNIT)/UNIT
    paid = evaluate(m, d, integer.ravel(), kind)
    require(paid >= lo-2.e-10, "rounded feasible")
    lo, hi = min(lo, actual, paid), max(hi, actual)
    return dict(mode=d.mode, kind=kind, x=x.reshape(-1, 6).tolist(), stops=ends(d.validate(x)).tolist(),
                lower=lo, upper=hi, rounded=paid, calibrated=[root(t, m.mean, kind) for t in (hi, lo)],
                executable=root(paid, m.mean, kind), diagnostics=meta)


def optimize(m, method, name=""):
    kind = "mean" if method == "neutral" else "risk"
    controller = Calendar("adaptive" if kind == "mean" else method)
    d = controller.domain
    x = d.original(3)
    x[4::6] = 0.
    trace = []
    start = time.monotonic()
    for step in range(512):
        cost, slope = m.planes(d.validate(x), kind)
        controller.cut(x, cost, slope)
        x, lo, hi, count = controller.price()
        trace.append((lo, hi, count))
        if step % 40 == 0:
            print(name, method, step, hi-lo, count, flush=True)
        if hi-lo < TOL:
            break
    meta = dict(seconds=time.monotonic()-start, calls=controller.calls, trace=trace,
                residual=float(controller.error))
    return record(m, d, controller.best, kind, lo, hi, meta)


def passive(m, now):
    d = Domain("adaptive")
    x = d.original(0)
    x[4::6] = 0.
    v = m.planes(d.validate(x), "risk")[0]
    dates = np.zeros((1, 16), int) if now else POLICY.repeat(2, 1)
    scores = v[PATH, dates].sum(1)
    i = int(scores.argmin())
    x.reshape(-1, 6)[d.address, 5] = np.arange(4) <= dates[i, :, None]
    return record(m, d, x, "risk", float(scores[i]), float(scores[i]), dict(choices=len(dates), selected=i))


def design():
    data = read("filtered-train.json")
    require(data["sources"] == data_sources(), "training")
    return data


def task(name):
    m = market(ROOT, PANEL, name, FIT, DESIGN)
    plans = ("shared", "adaptive") if name in SIMPLE else METHODS
    out = {}
    if name == SIMPLE[0]:
        out["retain"], out["reader"] = passive(m, True), passive(m, False)
    for method in plans:
        row = optimize(m, method, name)
        print("complete", name, method, row["executable"], flush=True)
        out[method] = row
        dump(ROOT/"structured"/("partial-"+name+".json"), dict(records=out, sources=SOURCES))
    return name, out


def fit(root, workers):
    global ROOT, PANEL, FIT, DESIGN, SOURCES
    torch.set_num_threads(1)
    ROOT, FIT, DESIGN, SOURCES = root, parameters(), design(), sources()
    PANEL = load(root, "dev")
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as jobs:
        tables = dict(jobs.map(task, ALL))
    passive_rows = tables[SIMPLE[0]]
    for name, models in tables.items():
        tests = [("adaptive", "shared")]
        if name not in SIMPLE:
            tests.extend([("adaptive", "initial"), ("initial", "shared")])
        for a, b in tests:
            require(models[a]["lower"] <= models[b]["upper"]+1.e-10, "nested schedules")
        require(models["adaptive"]["lower"] <= passive_rows["reader"]["upper"]+1.e-10 and
                models["shared"]["lower"] <= passive_rows["retain"]["upper"]+1.e-10, "free disposal")
    require(SOURCES == sources(), "same build")
    return dict(sources=SOURCES, plans=tables, tolerance=TOL, rows=len(PANEL["ids"]), workers=workers)


if __name__ == "__main__":
    dump(Path("filtered-plans.json"), fit(Path(os.environ["GRID_ROOT"]), 5))
