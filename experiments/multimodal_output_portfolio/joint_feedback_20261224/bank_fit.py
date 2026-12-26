"""Solve all support, preference, information and offer combinations on eight actors."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
import time

import numpy as np
from av_data import digest, dump
from bank_data import read, select
from bank_opt import Bank, design, deliver, tasks
from resource_opt import require


def check(problem, x, d, offers, result):
    require(x.min() >= 0. and (x <= problem.upper).all() and
            (problem.A @ x-problem.B).max() <= 1.e-11, "all histories")
    a = problem.increments(x)
    net, loss, used, _ = deliver(d["prior"], d["y"], offers, a, d["scale"])
    v, _, _, _, _, ref, cost = problem.value(x)
    err = max(abs(net-ref).max(), abs(used-cost).max())
    require(err < 1.e-10 and abs(v-result["value"]) < 1.e-11, "independent")
    upper = problem.bound(x, result["tau"])
    require(abs(upper["gap"]-result["gap"]) < 1.e-10, "bound")
    return dict(max_error=float(err), used=(d["w"] @ used).tolist(),
                loss=(d["w"] @ loss.mean(1)).tolist(),
                ce=problem.events.value(net, "fixed")[0], forward=problem.events.value(net, "forward")[0],
                amounts=(d["w"] @ a.sum(1).reshape(len(a), -1)).reshape(4, -1).tolist())


def fit(item):
    name, spec = item
    start = time.perf_counter()
    root = Path(os.environ["AV_CACHE"])
    subset, risk, mode, group = spec
    d = read(root, "cal", subset)
    offers = select(d, group)
    gram = design(d["prior"], d["y"], offers, d["scale"])
    problem = Bank(d, *spec, gram)
    result = problem.fit()
    x = result.pop("x")
    metrics = check(problem, x, d, offers, result)
    path = root/"bank"/(name+".npy")
    np.save(path, x, allow_pickle=False)
    return dict(**result, **metrics, table=digest(path), dimension=int(problem.free.sum()),
                compact=int(problem.limit.sum()), seconds=time.perf_counter()-start)


def nesting(rows):
    count = 0
    specs = dict(tasks())
    for name, (sub, risk, mode, group) in specs.items():
        upper = rows[name]["value"]+rows[name]["gap"]
        for key, (branch, obj, info, offer) in specs.items():
            if sub == branch and risk == obj and set(offer) <= set(group) and (
                    mode == info or mode == "feedback"):
                require(upper+1.e-9 >= rows[key]["value"], "nested sets")
                count += 1
    return count


def run():
    jobs = sorted(tasks(), key=lambda item: (item[1][2] == "feedback", len(item[1][-1])), reverse=True)
    rows = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fit, item): item[0] for item in jobs}
        for future in as_completed(futures):
            key = futures[future]
            r = rows[key] = future.result()
            print(key, round(r["value"], 8), "%.3g" % r["gap"], round(r["seconds"], 2), flush=True)
    return dict(models=rows, nesting=nesting(rows), sources={k: digest(k) for k in (
        "PORTFOLIO_BANK.md", "bank-cal-data.json", "bank_fit.py", "bank_opt.py",
        "bank_data.py", "dates_opt.py", "av_opt.py", "condition-freeze.json", "resource_opt.py")})


if __name__ == "__main__":
    os.umask(0o077)
    result = run()
    dump(Path("bank-freeze.json"), result)
    print(result["nesting"], max(x["gap"] for x in result["models"].values()))
