"""Calibrate joint four-head increments, neural participation and causal stops before outer evaluation."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import time
import numpy as np
from av_data import digest, dump
from exit_tree import POLICY
from rebalance_domain import Domain, MODES
from rebalance_master import Master
from rebalance_price import get, inverse, Market
from resource_opt import require

BODIES = ("leak", "centered")
METHODS = ("neural", *MODES, "constant")
TOL = 1.e-8


def sources():
    return {k: digest(k) for k in ("REBALANCE.md", "rebalance_stream.py", "rebalance-cal-inputs.json",
            "rebalance_price.py", "rebalance_domain.py", "rebalance_master.py", "rebalance_fit.py",
            "test_rebalance.py", "audience_transport.py", "exit_tree.py", "audience_utility.py")}


def incumbent(m):
    d = Domain("adaptive")
    values, residual, gap = [], 0., 0.
    for j in range(4):
        cost, _, r, _ = m.value(d.validate(d.original(j)))
        values.append(cost)
        residual = max(residual, r["error"])
        gap += r["gap"]
    dates = np.repeat(POLICY, 2, 1)
    price = np.asarray(values)[dates, np.arange(16)].sum(1)
    k = int(price.argmin())
    y = np.zeros((d.size, 6))
    y[d.address, 4:] = (np.arange(4) <= dates[k, :, None])[:, :, None]
    x = y.ravel()
    check = m.value(d.validate(x))[2]
    require(abs(check["value"]-price[k]) < 1.e-10, "common observation law")
    return d, x, float(price[k]), float(check["upper"]), dict(policy=k, rules=len(price),
                              max_residual=residual, total_pricing_gap=gap)


def optimize(m, mode, logger):
    controller = Master(mode)
    d = controller.domain
    x = d.original(1)
    residual = gap = 0.
    trace = []
    for i in range(320):
        val, grad, r, _ = m.value(d.validate(x))
        residual, gap = max(residual, r["error"]), max(gap, r["gap"])
        controller.cut(x, val, grad)
        controller.candidate(x, val, r["gap"])
        x, lower, upper, updated = controller.price()
        trace.append([lower, upper, r["value"], updated])
        if i % 20 == 0:
            print(logger, i, upper-lower, updated, flush=True)
        if upper-lower < TOL:
            break
    best = controller.best
    check = m.value(d.validate(best))[2]
    require(abs(upper-check["upper"]) < 1.e-9 and upper-lower < TOL and lower <= upper+1.e-10,
            "re-evaluated optimum")
    return d, best, lower, upper, dict(trace=trace, max_dual_error=float(controller.error),
                        calls=controller.calls, max_residual=residual, max_pricing_gap=gap)


def task(job):
    body, kind = job
    name = body+"_"+kind
    start = time.monotonic()
    m = Market(get(ROOT, "cal", body), kind == "constant")
    if kind == "neural":
        d, x, lower, upper, rec = incumbent(m)
    else:
        d, x, lower, upper, rec = optimize(m, "adaptive" if kind == "constant" else kind, name)
    record = dict(**rec, lower=lower, upper=upper, ce=[inverse(upper, m.mean), inverse(lower, m.mean)],
            mean=m.mean, mode=d.mode, x=x.reshape(-1, 6).tolist(), n=len(m.history), cells=len(m.w),
            seconds=time.monotonic()-start)
    dump(ROOT/"rebalance"/(name+".json"), dict(record=record, sources=sources()))
    print(name, "done", record["ce"], flush=True)
    return name


def collect(root):
    book = {k: {} for k in BODIES}
    bound = sources()
    for body, kind in product(BODIES, METHODS):
        data = json.loads((root/"rebalance"/(body+"_"+kind+".json")).read_bytes())
        require(data["sources"] == bound, "stale control")
        row = data["record"]
        Domain(row["mode"]).validate(np.array(row["x"]).ravel())
        require(row["n"] == 512 and row["cells"] == 11869 and row["upper"]-row["lower"] < TOL, "fit")
        book[body][kind] = row
    for k in book.values():
        for left, right in (("adaptive", "initial"), ("initial", "shared"), ("adaptive", "neural")):
            require(k[left]["lower"] <= k[right]["upper"]+1.e-10, "nested control")
    return dict(sources=bound, models=book)


def run(root):
    global ROOT
    ROOT = root
    jobs = list(product(BODIES, METHODS))
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        list(pool.map(task, jobs[::2]+jobs[1::2]))
    return collect(root)


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("rebalance-freeze.json"), run(Path(os.environ["AV_CACHE"])))
