"""No eight-person warm starts. Fit with one calibration actor excluded at a time."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import json
import os
from pathlib import Path
import time

import numpy as np
from av_data import digest, dump, identity, weights
from bank_data import read
from bank_opt import deliver
from reserve_opt import Reserve, tasks
from reserve_polish import polish
from resource_opt import require


def sources():
    return {k: digest(k) for k in ("CROSS_ACTOR.md", "cross_actor_fit.py", "bank-cal-data.json",
                                   "bank_data.py", "bank_opt.py", "dates_opt.py", "reserve_opt.py",
                                   "reserve_polish.py", "reserve_price.py", "av_data.py", "av_opt.py")}


@lru_cache(None)
def data(root, subset):
    return read(root, "cal", subset)


def split(d, j):
    actors = np.unique(d["ids"])
    require(len(actors) == 8, "cohort")
    test = d["ids"] == actors[j]

    def take(mask):
        pack = {k: (v if k == "scale" else v[mask]) for k, v in d.items()}
        pack["w"] = weights(pack["ids"])
        return pack

    fit, hold = take(~test), take(test)
    require(set(fit["ids"]).isdisjoint(hold["ids"]) and len(np.unique(fit["ids"])) == 7,
            "actor exclusion")
    return fit, hold, np.flatnonzero(test)


def work(key, j):
    root = Path(os.environ["AV_CACHE"])
    spec = dict(tasks())[key]
    folder = root/"cross-actor"
    out = folder/(key+f"-{j}.json")
    if out.exists():
        saved = json.loads(out.read_bytes())
        require(saved["sources"] == sources() and saved["table"] == digest(out.with_suffix(".npy")),
                "stage identity")
        return saved
    start = time.perf_counter()
    train, test, _ = split(data(root, spec[0]), j)
    # Do not construct the excluded actor's scores or criterion before completing the fit.
    p = Reserve(train, *spec)
    opt = p.fit()
    best, final = polish(p, opt.pop("x"), opt)
    np.save(out.with_suffix(".npy"), best, allow_pickle=False)
    require(final["upper"] >= p.value(p.hold)[0]-1.e-10, "full reference")
    proto = Reserve(test, *spec)
    require(proto.violation(best) < 1.e-10, "future paths")
    actual, _, _, _ = deliver(test["prior"], test["y"], test["offers"], proto.increments(best),
                               test["scale"])
    require(abs(actual-proto.value(best)[5]).max() < 1.e-10, "direct held vectors")
    row = dict(width=len(best), train=identity(train), test=identity(test),
               table=digest(out.with_suffix(".npy")), sources=sources(),
               trial=opt, final=final, seconds=time.perf_counter()-start)
    dump(out, row)
    return row


def run(root):
    (root/"cross-actor").mkdir(mode=0o700, exist_ok=True)
    ordered = sorted(tasks(), key=lambda z: (z[1][2] == "feedback", z[1][3] == "floor"), reverse=True)
    jobs = [(key, j) for j in range(8) for key, spec in ordered]
    # Spread the costliest instances evenly, while making each fold independently recoverable.
    jobs.sort(key=lambda z: "feedback" not in z[0])
    with ProcessPoolExecutor(max_workers=6) as pool:
        worklist = [pool.submit(work, k, j) for k, j in jobs]
        for count, job in enumerate(as_completed(worklist), 1):
            row = job.result()
            if count % 4 == 0:
                print(count, "%.4g" % row["final"]["gap"], round(row["seconds"], 2), flush=True)
    rows = {}
    for k, _ in tasks():
        cases = []
        for j in range(8):
            file = root/"cross-actor"/(k+f"-{j}.json")
            row = json.loads(file.read_bytes())
            require(row.pop("sources") == sources() and digest(file.with_suffix(".npy")) == row["table"],
                    "result")
            old = row["trial"]
            row["trial"] = {tag: old[tag] for tag in ("status", "gap", "value", "steps", "tau")}
            cases.append(row)
        # Keep the per-fold details local, release only aggregate optimization and table identities.
        rows[k] = dict(folds=len(cases), peak=max(q["final"]["gap"] for q in cases),
                       start_peak=max(q["trial"]["gap"] for q in cases),
                       seconds=sum(q["seconds"] for q in cases),
                       warnings=sum(q["trial"]["status"] != 0 for q in cases),
                       refined=sum(len(q["final"]["passes"]) > 1 for q in cases),
                       tables=[q["table"] for q in cases])
    return dict(sources=sources(), models=rows)


if __name__ == "__main__":
    os.umask(0o077)
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("cross-actor-freeze.json"), result)
    print(len(result["models"]), max(v["peak"] for v in result["models"].values()))
