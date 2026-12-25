"""Retain the full neural reference as a feasible point while jointly fitting extra orders."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
import time
import numpy as np
from av_data import digest, dump
from bank_data import read
from bank_opt import deliver
from reserve_opt import Reserve, tasks
from resource_opt import require


def bindings():
    return {k: digest(k) for k in ("RESERVE.md", "reserve_opt.py", "reserve_fit.py", "bank-freeze.json",
                                   "bank-cal-data.json", "bank_opt.py", "dates_opt.py", "bank_data.py")}


def fit(item):
    key, spec = item
    start = time.perf_counter()
    root = Path(os.environ["AV_CACHE"])
    folder = root/"retention"
    data = read(root, "cal", spec[0])
    p = Reserve(data, *spec)
    fit = p.fit()
    x = fit.pop("x")
    v, _, _, _, _, score, cost = p.value(x)
    y, loss, used, _ = deliver(data["prior"], data["y"], data["offers"], p.increments(x), data["scale"])
    err = max(abs(score-y).max(), abs(used-cost).max())
    require(p.violation(x) < 1.e-10 and abs(v-fit["value"]) < 1.e-11 and err < 1.e-10, "verification")
    hold = p.value(p.hold)[0]
    require(v+fit["gap"] >= hold-1.e-10, "reference support")
    path = folder/(key+".npy")
    np.save(path, x, allow_pickle=False)
    row = dict(**fit, spec=spec, sources=bindings(), table=digest(path), hold=hold, error=err,
               retention=(p.w @ x[p.cut:][p.nodes]).tolist(), fixed=p.events.value(y, "fixed")[0],
               forward=p.events.value(y, "forward")[0], floor=float((p.individual(y)[0]-p.base).min()),
               seconds=time.perf_counter()-start, dimension=int(p.free.sum()))
    dump(folder/(key+".json"), row)
    return row


def run(root):
    frozen = json.loads(Path("bank-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in frozen["sources"].items()), "parent")
    (root/"retention").mkdir(mode=0o700, exist_ok=True)
    items = sorted(tasks(), key=lambda item: (item[1][2] == "feedback", item[1][3] == "floor"),
                   reverse=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = {pool.submit(fit, item): item[0] for item in items}
        for job in as_completed(jobs):
            row = job.result()
            print(jobs[job], row["status"], "%.8f" % row["value"], "%.3g" % row["gap"],
                  round(row["seconds"], 2), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(os.environ["AV_CACHE"]))
