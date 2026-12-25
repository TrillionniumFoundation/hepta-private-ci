"""Charge rounding inside the lower bound, including every activated constraint."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
from pathlib import Path
import time

import numpy as np
import torch
from av_data import digest, dump
from bounded_risk import PRIMARY, curve
from debit import PRICES, UNIT
from exchange import LOT
from exchange_fit import saved, restore, SEEDS
from filtered_data import opening, load
from filtered_market import Market, PREFIX
from resource_opt import require
from switching import H, ERROR, vertex
from switching_fit import BODIES, MODES, Master, sources as training
from switching_market import Risk, Terms, EPS, paths
from verify_ewt import read


def bound(m, q, result):
    """One support: for each observation bound loss of the linear price through online rounding."""
    a = np.einsum("na,natk->ntk", q, result.amount)
    loss, fee, y, jac = m.losses(a)
    require(abs(fee-result.fee).max() < 1.e-12, "fixed calendar")
    f, slope, _ = curve(y, m.p[:, None, :], PRIMARY)
    g = np.column_stack((f.mean((1, 2)), loss.mean((1, 2))))
    cost = np.einsum("nst,nstij->nij", slope, jac)/4.
    active = loss == loss.max(3, keepdims=True)
    coefficients = .125+.5*active/active.sum(3, keepdims=True)
    h = jac-PREFIX[..., None]*np.array(PRICES)/4096.
    by_head = np.einsum("nstj,nstij->nij", 1./coefficients, h)/4.
    # Since each day's error sums to zero, use the oscillation, not the sum of moduli.
    price = np.diff(cost/PRICES, axis=1)
    multi = np.ptp(price, axis=2)
    # Single-head derivative has three zero entries, one priced coefficient per date.
    individual = abs(np.diff(by_head/PRICES, axis=1))
    radius = np.array(ERROR[:3])*LOT
    allowance = np.column_stack((multi @ radius, np.einsum("t,ntj->nj", radius, individual)))
    require(np.isfinite(allowance).all() and allowance.min() >= 0., "allowance")
    # A change by a constant over all eight virtual histories is irrelevant to a simplex.
    # Check the projected price actually belongs to the same active-face support.
    actual = np.concatenate((np.einsum("ntj,natj->na", cost, result.amount)[:, None],
                             np.einsum("ntj,natj->nja", by_head, result.amount)), 1)
    old, expected = result.evaluate(q, m.p, True)
    gap = float(np.max(np.ptp(actual-expected, axis=-1)))
    require(gap < 1.e-8 and abs(old-g).max() < 1.e-9, "projected gradient")
    return allowance, g, gap


def adjusted(risk, markets, x, protect):
    p, c, a, b = risk(x, protect)
    q = x.reshape(H, H)[risk.leaf]
    rows = [bound(m, q, t) for m, t in zip(markets, risk.stats)]
    padding, check = (np.mean(v, 0) for v in list(zip(*rows))[:2])
    err = max(v[2] for v in rows)
    base = risk.raw(x, False)
    require(abs(check-base).max() < 1.e-9, "same support point")
    adj = np.bincount(risk.leaf, weights=padding[:, 0]*risk.w, minlength=H)
    if protect:
        # These maximize the continuous exposure at this cut, as in switching_market.
        who = np.argmax(base-risk.ref, 0)
        adj = np.r_[(1.-EPS)*adj, EPS*padding[who[0], 0]]
        over = np.r_[(1.-EPS)*(risk.w @ padding[:, 1:])+EPS*padding[who[1:], np.arange(1, 5)],
                      [padding[ids, 0].mean() for ids in risk.groups]]
        c = c-over
    return (p-adj, c, a, b), padding.max(0), err


def solve(risk, markets, spec, mode):
    master = Master(mode)
    start = time.monotonic()
    x = np.array(spec["continuous"])
    paid = np.array(spec["q24"])/UNIT
    high = spec["value"]
    worst = np.zeros(5)
    trace, support_gap = [], 0.
    for i in range(48):
        cuts, pad, err = adjusted(risk, markets, x, master.tests)
        support_gap = max(support_gap, err)
        master.add(x, *cuts)
        worst = np.maximum(worst, pad)
        trial = master.solve()
        trace.append(master.lower)
        require(master.lower < high+1.e-10, "executable upper")
        if i >= 2 and (high-master.lower < 2.e-7 or
                       i > 8 and trace[-1]-trace[-6] < 1.e-10):
            break
        x = (paid if i == 0 else vertex(0) if i == 1 else trial)
    return dict(lower=master.lower, upper=high, gap=high-master.lower, dual_error=master.gap,
                cuts=trace, support_gap=support_gap, maximum_padding=worst.tolist(), seconds=time.monotonic()-start)


def job(body):
    start = opening(DATA["x"], FIT["stats"]["prior"])
    terms, markets = [], []
    for seed in SEEDS:
        model = restore(ROOT, f"{body}_exchange_risk_{seed}", FIT)
        sets = paths(model, DATA["x"], DATA["colors"])
        terms.append(Terms(DATA, FIT["design"], start, *sets))
        markets.append(Market(DATA, sets[1][:, None], sets[2][:, None], FIT["design"], FIT["stats"]["prior"]))
    common = Risk(DATA, FIT["design"], terms)
    out = {}
    for mode in MODES:
        out[mode] = solve(common, markets, SPECS[body][mode], mode)
        print(body, mode, len(out[mode]["cuts"]), out[mode]["gap"], flush=True)
    return body, out


def run(root):
    global ROOT, DATA, FIT, SPECS
    torch.set_num_threads(1)
    FIT = saved()
    d = read("switching-plans.json")
    require(d["sources"] == training(), "fit")
    ROOT, DATA, SPECS = root, load(root, "dev"), d["schedules"]
    with ProcessPoolExecutor(3, mp_context=mp.get_context("fork")) as pool:
        rows = dict(pool.map(job, BODIES))
    src = ("switching_bound.py", "switching.py", "switching_market.py", "switching_fit.py",
           "switching-plans.json", "switching-dev-scores.json", "filtered_market.py", "bounded_risk.py")
    return dict(sources={k: digest(k) for k in src}, results=rows, lot=LOT, error=ERROR)


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("switching-bounds.json"), run(Path(os.environ["GRID_ROOT"])))
