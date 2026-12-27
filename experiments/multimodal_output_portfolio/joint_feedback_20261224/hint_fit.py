"""Robust control inside each cell of a finite delivery signal, with global upper bounds."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump, identity
from dates_opt import Allocation, SUBSETS
from clock_opt import BASE, Clock
from hint_opt import bits, book, choose, embed, lower_bound, paired
from resource_opt import require


def checked(path, record):
    require(digest(path) == record["table"], "allocation")
    return np.load(path, allow_pickle=False)


def solve(arg):
    subset, mask = arg
    root = Path(os.environ["AV_CACHE"])
    old, lock, known = [json.loads(Path(s+".json").read_bytes())
                        for s in ("dates-freeze", "dates-data", "clock-freeze")]
    with np.load(root/"dates"/(subset+".npz"), allow_pickle=False) as f:
        data = dict(f)
    require(identity(data) == lock["sets"][subset]["data"], "fixed data")
    spec = (subset, "dist", "feedback")
    name = subset+"_dist_feedback"
    previous = known["models"][name]
    problem = Clock(data, spec)
    base, paths = {}, {}
    for k in BASE:
        source = Allocation(data, subset, "forward", "dist", k.split("_")[-1])
        key = subset+"_"+k
        action = checked(root/"dates"/(key+".npy"), old["policies"][key])
        paths[k] = embed(source, problem, action)
        base[k] = problem.details(paths[k], 0.)[0]
        require(abs(base[k]-previous["baselines"][k]).max() < 1.e-11, "comparator")
    target = np.max(list(base.values()), 0)
    keep = bits(mask)
    slots = np.flatnonzero(keep)
    stop = int(slots[-1])
    cutoff = 4*((1 << (stop+2))-2)
    problem.upper[cutoff:] = 0.
    problem.free = problem.upper > 0.
    # An erroneous early message is still executable at later times, with zero new amounts.
    for a in paths.values():
        a[cutoff:] = 0.
    witness = min(BASE, key=lambda k: -min((base[k]-target)[keep]))
    witness_margin = min((base[witness]-target)[keep])
    if len(slots) == 1:
        row = previous["known"][stop]
        trial = checked(root/"clocks"/f"{name}_end{stop}.npy", row)
        high = row["value"]+row["gap"]-target[stop]
        source = "known"
    elif len(slots) == 4:
        row = previous["robust"]["protect"]
        trial = checked(root/"clocks"/(name+"_protect.npy"), row)
        high = row["upper"]
        source = "unknown"
    else:
        start = np.mean([checked(root/"clocks"/f"{name}_end{i}.npy", previous["known"][i])
                         for i in slots], 0)
        require(target.min() > 0., "inactive margin")
        reduced = np.where(keep, target, lower_bound(data["q"])-2.)
        row = problem.robust(reduced, start)
        trial = row.pop("x")
        high = row["value"]+row["gap"]
        source = "new"
    curve = problem.details(trial, 0.)[0]
    value = min((curve-target)[keep])
    if witness_margin > value:
        trial = paths[witness]
        curve = problem.details(trial, 0.)[0]
        value = min((curve-target)[keep])
        source = "embedded"
    require(value <= high+1.e-10 and np.all((trial >= 0.) & (trial <= problem.upper))
            and (problem.A @ trial-problem.B).max() < 1.e-10, "policy")
    path = root/"hints"/f"{subset}_{mask}.npy"
    np.save(path, trial, allow_pickle=False)
    return dict(low=value, high=max(high, value), ce=curve.tolist(), target=target.tolist(),
                source=source, table=digest(path), witness=witness, witness_margin=witness_margin,
                fitted_gap=row["gap"])


def train(root):
    old = json.loads(Path("clock-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in old["source"].items()) and
            old["parent"] == digest("dates-freeze.json"), "sources")
    (root/"hints").mkdir(mode=0o700, exist_ok=True)
    keys = [(s, m) for s in SUBSETS for m in range(1, 16)]
    rows = {s: {} for s in SUBSETS}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for (s, m), row in zip(keys, pool.map(solve, keys), strict=True):
            rows[s][str(m)] = row
    records = book(rows)
    for r in records:
        if r["count"] == 2:
            r["error"] = {k: paired(r["masks"], z, z["1"]["target"]) for k, z in rows.items()}
    return dict(subsets=rows, codes=records, any=choose(records, False), ordered=choose(records, True),
                source={k: digest(k) for k in ("HINT.md", "hint_opt.py", "hint_fit.py",
                                              "clock-freeze.json", "dates-data.json")})


if __name__ == "__main__":
    os.umask(0o077)
    result = train(Path(os.environ["AV_CACHE"]))
    dump(Path("hint-freeze.json"), result)
    print(result["any"], result["ordered"])
