"""Integer correction at a fractional support solution. Acceptance uses actual nonlinear scores."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
from pathlib import Path
import time
import numpy as np
import torch
from scipy.optimize import Bounds, LinearConstraint, milp
from av_data import digest, dump
from debit import UNIT
from filtered_data import load, parameters, BODIES
from filtered_solve import design
from filtered_market import market
from resource_opt import require
from shield_fit import Supports, sources as raw_sources
from shield_oracle import Oracle, DIM, capacity, export, adaptive, rounded
from verify_ewt import read


def nearby(x, evaluation, margin, width):
    pieces, constraints, df, dg = evaluation
    base = np.floor(x*UNIT)
    frac = x*UNIT-base
    # One box in integer lots. Never force a positive quantity of an unused head.
    live = (x.reshape(-1, 4).max(0) > 0.)
    active = np.r_[live, np.ones(len(constraints)-4, dtype=bool)]
    small, big = np.maximum(-base, -width), np.minimum(UNIT-base, width)
    small.reshape(-1, 4)[:, ~live] = 0.
    big.reshape(-1, 4)[:, ~live] = 0.
    matrix = capacity()
    rhs = UNIT-matrix @ base
    # Work in lots and correct for the residual from rounding down. The gradient of
    # one active maximum suffices for a proposal, never for admitting it.
    safety = dg[active]
    budget = -(constraints[active]+margin)*UNIT+safety @ frac
    scale = 1./np.maximum(abs(safety).max(1), 1.e-9)
    lhs = np.vstack((matrix, safety*scale[:, None]))
    b = np.r_[rhs, budget*scale]
    rhs = LinearConstraint(lhs, -np.inf, b)
    res = milp(df.sum(0)*1000., integrality=np.ones(DIM), bounds=Bounds(small, big), constraints=rhs,
               options=dict(time_limit=1., node_limit=200, mip_rel_gap=1.e-5))
    if res.x is None:
        return None
    plan = (base+np.rint(res.x))/UNIT
    if (matrix @ plan).max() > 1.+1.e-14 or plan.min() < 0.:
        return None
    return plan


def polish(m, ref, unrestricted, first, original):
    oracle = Oracle(m, ref)
    verify = oracle.full(first)
    require(abs(verify["criterion"]-original["upper"]) < 1.e-11 and max(verify["constraints"]) <= 0.,
            "same incumbent")
    selected, hi = first.copy(), original["upper"]
    lo = original["lower"]
    bundle = Supports()
    bundle.add(ref, *oracle(ref))
    x = unrestricted
    attempts = []
    start = time.monotonic()
    for i in range(110):
        observation = oracle(x)
        bundle.add(x, *observation)
        if observation[0].sum() < hi and (i in (24, 36, 48, 64, 78, 90, 100, 109) or
                                          abs(observation[0].sum()-lo) < 1.e-9):
            proposals = [("down", rounded(x))]
            for box, delta in ((1, 1.e-10), (2, 1.e-9), (8, 5.e-9), (32, 2.e-8)):
                proposals.append((str(box), nearby(x, observation, delta, box)))
            for name, q in proposals:
                if q is None:
                    attempts.append([i, name, None, None])
                    continue
                export(q)
                actual, limits = oracle(q, False)
                value = float(actual.sum())
                attempts.append([i, name, value, float(limits.max())])
                if value < hi and limits.max() <= 0.:
                    selected, hi = q, value
        x, dual = bundle.solve()
        lo = max(lo, dual)
        require(lo < hi+1.e-9, "supported price")
        if hi-lo < 1.e-9 or (i > 66 and hi-lo < 1.e-8):
            break
    result = oracle.full(selected)
    require(result["criterion"] == hi and max(result["constraints"]) <= 0. and hi < 0., "judgment")
    return dict(plan=export(selected), diagnostics=attempts, supports=len(bundle.lines), lower=lo, upper=hi,
                width=max(0., hi-lo), seconds=time.monotonic()-start, oracle_calls=oracle.calls,
                residual=float(bundle.error), result=result)


def task(name):
    m = market(ROOT, DATA, name, FIT, DESIGN)
    row = FIRST[name]
    old = read("filtered-plans.json")["plans"][name]
    out = polish(m, adaptive(old["shared"]), adaptive(old["adaptive"]), adaptive(row["plan"]), row)
    print(name, out["lower"], out["upper"], out["width"], out["result"]["constraints"], flush=True)
    return name, out


def sources():
    return raw_sources() | {k: digest(k) for k in ("shield_round.py", "shield-dev.json")}


def solve(root):
    global ROOT, DATA, FIT, DESIGN, FIRST
    torch.set_num_threads(1)
    ROOT, DATA, FIT, DESIGN = root, load(root, "dev"), parameters(), design()
    info = read("shield-dev.json")
    require(info["sources"] == raw_sources(), "fixed constraints")
    FIRST = info["models"]
    with ProcessPoolExecutor(3, mp_context=mp.get_context("fork")) as pool:
        return dict(models=dict(pool.map(task, BODIES)), sources=sources())


if __name__ == "__main__":
    dump(Path("shield-round.json"), solve(Path(os.environ["GRID_ROOT"])))
