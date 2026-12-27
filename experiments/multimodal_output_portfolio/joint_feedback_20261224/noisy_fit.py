"""Bracket the flip rate by feasible and impossible points. Unknown points change no bound."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path

import numpy as np
from av_data import digest, dump, identity
from av_opt import ETA
from dates_opt import SUBSETS
from hint_fit import checked
from noisy_opt import Pair, combine, require

GRID = (0., .005, .010, .020)
WIDTH = .0001


def load(root, label):
    freeze = json.loads(Path("hint-freeze.json").read_bytes())
    parent = json.loads(Path("dates-data.json").read_bytes())
    require(freeze["any"]["selected"] == [7, 8] and
            all(digest(f) == v for f, v in freeze["source"].items()), "partition")
    r = freeze["subsets"][label]
    with np.load(root/"dates"/(label+".npz"), allow_pickle=False) as f:
        data = dict(f)
    require(identity(data) == parent["sets"][label]["data"], "training")
    pair = Pair(data, label, r["7"]["target"])
    start = np.stack([checked(root/"hints"/f"{label}_{k}.npy", r[k]) for k in ("7", "8")])
    return pair, start, r


def name(rate):
    return f"{rate:.12f}"


def decide(row):
    if row["low"] > 1.e-10:
        return "feasible"
    if row["upper"] < -1.e-10:
        return "impossible"
    return "unknown"


def solve(pair, x, original, label, rate, dest, table, tight=False):
    file = dest/(label+"_"+name(rate)+".npy")
    if rate == 0.:
        z = np.array([original["7"]["ce"], original["8"]["ce"]])
        raw = combine(z, rate)[0]-pair.target
        row = dict(rate=0., low=min(raw), upper=min(original["7"]["high"], original["8"]["high"]),
                   raw=raw.tolist(), stages=z.tolist(), fixed=min(raw))
        candidate = x
    else:
        if table:
            key = min(table, key=lambda k: abs(table[k]["rate"]-rate))
            start = checked(dest/(label+"_"+key+".npy"), table[key])
        else:
            start = x
        row = pair.optimize(rate, start, tight=tight)
        candidate = row.pop("plans")
        row["fixed"] = min(pair.assess(x, rate)[0])
        row["upper"] = row["high"]
        if rate in GRID or decide(row) == "unknown" or tight:
            # Sum of conditional CE improvements bounds the pooled change from above.
            extra = pair.independent(row, candidate)
            raw = np.array(row["raw"])
            price = np.array(row["prices"])
            offset = np.log(price @ np.exp(ETA*(raw-raw.min())))/ETA
            extra["offset"] = offset
            alt = row["low"] + offset + extra["weighted_upper"]
            require(alt >= row["low"]-1.e-9, "conditional upper")
            row["upper"] = min(row["high"], max(row["low"], alt))
            row["independent"] = extra
        require(row["fixed"] <= row["upper"]+1.e-9, "fixed competitor")
    require((candidate >= 0.).all() and (candidate.ravel() <= pair.upper).all()
            and max(pair.A @ candidate.ravel()-pair.B) < 1.e-10, "two messages")
    np.save(file, candidate, allow_pickle=False)
    row["table"] = digest(file)
    row["decision"] = decide(row)
    table[name(rate)] = row
    dump(dest/(label+"-current.json"), table)
    print(label, name(rate), row["low"], row["upper"], row["decision"], flush=True)


def limits(table):
    low = max(z["rate"] for z in table.values() if z["decision"] == "feasible")
    hi = min(z["rate"] for z in table.values() if z["decision"] == "impossible")
    require(low < hi, "order")
    return low, hi


def search(label):
    root = Path(os.environ["AV_CACHE"])
    dest = root/"error"
    p, x, original = load(root, label)
    table = {}
    for rate in GRID:
        solve(p, x, original, label, rate, dest, table)
    if not any(z["decision"] == "impossible" for z in table.values()):
        solve(p, x, original, label, .5, dest, table)
    for _ in range(20):
        low, hi = limits(table)
        if hi-low < WIDTH:
            break
        # Unknown probes split the region for the next query, never the certified bracket.
        points = sorted([low, hi]+[z["rate"] for z in table.values() if low < z["rate"] < hi])
        left, right = max(zip(points, points[1:]), key=lambda t: t[1]-t[0])
        solve(p, x, original, label, (left+right)/2., dest, table, tight=len(points) > 2)
    return table


def train(root):
    dest = root/"error"
    dest.mkdir(mode=0o700, exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = dict(zip(SUBSETS, pool.map(search, SUBSETS), strict=True))
    boxes = {s: limits(rows[s]) for s in SUBSETS}
    common = [min(v) for v in zip(*boxes.values())]
    for s in SUBSETS:
        if name(common[0]) not in rows[s]:
            p, x, original = load(root, s)
            solve(p, x, original, s, common[0], dest, rows[s], tight=True)
        require(rows[s][name(common[0])]["decision"] == "feasible", "joint feasibility")
    return dict(boxes=boxes, common=common, results=rows, precision=WIDTH,
                sources={f: digest(f) for f in ("noisy_fit.py", "noisy_opt.py", "NOISY_HINT.md",
                                                "hint-freeze.json", "dates-data.json", "clock_opt.py")})


if __name__ == "__main__":
    os.umask(0o077)
    result = train(Path(os.environ["AV_CACHE"]))
    dump(Path("noisy-freeze.json"), result)
    print(result["common"])
