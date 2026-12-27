"""Fit the three fixed prefixes with and without a held actor. Keep all detailed rows private."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
import time

import numpy as np
from after_opt import After, tasks
from av_data import digest, dump
from bank_opt import deliver
from cross_actor_fit import data, split
from reserve_polish import polish
from resource_opt import require


def binding():
    return {k: digest(k) for k in ("AFTER.md", "after_fit.py", "after_opt.py", "reserve_opt.py",
        "reserve_price.py", "reserve_polish.py", "cross_actor_fit.py", "bank-cal-data.json",
        "bank_data.py", "bank_opt.py", "dates_opt.py", "av_data.py", "av_opt.py")}


def run_one(job):
    name, fold = job
    root = Path(os.environ["AV_CACHE"])
    dest = root/"after"/f"{name}-{fold}.json"
    if dest.exists():
        row = json.loads(dest.read_bytes())
        require(row["sources"] == binding() and row["table"] == digest(dest.with_suffix(".npy")),
                "restart")
        return row
    start = time.perf_counter()
    spec = dict(tasks())[name]
    cal = data(root, spec[1])
    train = cal if fold == 8 else split(cal, fold)[0]
    prob = After(train, *spec)
    initial = prob.fit()
    x, prices = polish(prob, initial.pop("x"), initial)
    y, _, cost, _ = deliver(train["prior"], train["y"], train["offers"], prob.increments(x), train["scale"])
    v, _, _, _, _, score, due = prob.value(x)
    hold = prob.value(prob.hold)
    k = spec[0]
    initial_gap = float(abs(y[:, :k]-hold[5][:, :k]).max())
    err = max(initial_gap, abs(score-y).max(), abs(due-cost).max(), abs(v-prices["value"]))
    require(err < 1.e-10 and prices["upper"] >= hold[0]-1.e-10
            and prob.violation(x) < 1.e-10, "candidate")
    np.save(dest.with_suffix(".npy"), x, allow_pickle=False)
    row = dict(sources=binding(), table=digest(dest.with_suffix(".npy")), initial=initial, final=prices,
               base=float(hold[0]), prefix=initial_gap, error=float(err), seconds=time.perf_counter()-start)
    dump(dest, row)
    return row


def run(root):
    folder = root/"after"
    folder.mkdir(mode=0o700, exist_ok=True)
    jobs = [(name, j) for j in [8, *range(8)] for name, spec in tasks()]
    jobs.sort(key=lambda z: ("feedback" not in z[0], z[0][1]))
    with ProcessPoolExecutor(max_workers=6) as pool:
        work = [pool.submit(run_one, job) for job in jobs]
        for i, stage in enumerate(as_completed(work), 1):
            row = stage.result()
            if i % 8 == 0:
                print(i, "%.3g" % row["final"]["gap"], round(row["seconds"], 2), flush=True)
    rows = {}
    for name, spec in tasks():
        entries = []
        for j in range(9):
            file = folder/f"{name}-{j}.json"
            r = json.loads(file.read_bytes())
            require(r["sources"] == binding() and r["table"] == digest(file.with_suffix(".npy")), "table")
            entries.append(r)
        all_people = entries[8]
        rows[name] = dict(tables=[r["table"] for r in entries],
                          peak=max(r["final"]["gap"] for r in entries),
                          original_peak=max(r["initial"]["gap"] for r in entries),
                          error=max(r["error"] for r in entries), prefix=max(r["prefix"] for r in entries),
                          warnings=sum(r["initial"]["status"] != 0 for r in entries),
                          refined=sum(len(r["final"]["passes"]) > 1 for r in entries),
                          seconds=sum(r["seconds"] for r in entries), base=all_people["base"],
                          value=all_people["final"]["value"], upper=all_people["final"]["upper"])
    for name in rows:
        if "feedback" in name:
            require(rows[name]["upper"]+1.e-9 >= rows[name.replace("feedback", "single")]["value"],
                    "inclusion")
    return dict(models=rows, jobs=len(jobs), sources=binding())


if __name__ == "__main__":
    os.umask(0o077)
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("after-freeze.json"), result)
    print(result["jobs"], max(r["peak"] for r in result["models"].values()))
