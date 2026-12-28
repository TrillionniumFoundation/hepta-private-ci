"""Freeze fixed-deadline values, common robust plans and clock-induced best responses."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump, identity
from clock_opt import BASE, OBJECTIVES, Clock, choices, expected, at_clock
from dates_opt import Allocation
from resource_opt import require


def save(root, name, policy, r):
    x = r.pop("x")
    require(np.all((x >= 0) & (x <= policy.upper)) and
            max(policy.A @ x-policy.B) <= 1.e-10, "all paths")
    path = root/"clocks"/(name+".npy")
    np.save(path, x, allow_pickle=False)
    r["table"] = digest(path)
    return x


def references(root, data, subset, parent):
    table = {}
    for key in BASE:
        name = subset+"_"+key
        dest = root/"dates"/(name+".npy")
        require(digest(dest) == parent["policies"][name]["table"], "base decision")
        policy = Allocation(data, subset, "forward", "dist", key.split("_")[-1])
        y = policy.value(np.load(dest, allow_pickle=False))[5]
        v = expected(y, data["w"])[0]
        table[key] = v.tolist()
    return table


def solve(item):
    name, spec = item
    subset = spec[0]
    root = Path(os.environ["AV_CACHE"])
    parent = json.loads(Path("dates-freeze.json").read_bytes())
    lock = json.loads(Path("dates-data.json").read_bytes())
    with np.load(root/"dates"/(subset+".npz"), allow_pickle=False) as rows:
        data = dict(rows)
    require(identity(data) == lock["sets"][subset]["data"], "training")
    baselines = references(root, data, subset, parent)
    comparator = np.max(list(baselines.values()), 0)
    fixed = []
    actions = []
    for t, m in enumerate(np.eye(4)):
        p = Clock(data, spec, m)
        r = p.fit()
        x = save(root, f"{name}_end{t}", p, r)
        require((p.increments(x)[:, t+1:] == 0.).all(), "unused future")
        actions.append(x)
        fixed.append(r)
    target = np.array([r["value"] for r in fixed])
    bounds = np.array([r["gap"] for r in fixed])
    table = {}
    for goal in OBJECTIVES:
        v = target if goal == "regret" else comparator
        problem = Clock(data, spec)
        row = problem.robust(v, np.mean(actions, 0))
        x = save(root, name+"_"+goal, problem, row)
        cond = np.asarray(row["ce"])
        require((cond <= target + bounds+1.e-10).all(), "clairvoyance bound")
        law = np.array(row["law"])
        alternative = Clock(data, spec, law)
        # Start again from the generic feasible point rather than the minimax solution.
        response = alternative.fit()
        save(root, name+"_"+goal+"_response", alternative, response)
        used = at_clock(cond, law)
        improvement = response["value"]-used
        require(improvement <= row["smooth"]+row["slope"]+1.e-9 and
                improvement+response["gap"] >= -1.e-9, "clock support")
        row.update(target=v.tolist(), response=response, induced=used, improvement=improvement,
                   lower=row["value"]-(bounds.max() if goal == "regret" else 0.),
                   upper=row["value"]+row["gap"])
        table[goal] = row
    print(name, max(bounds), *(table[k]["gap"] for k in OBJECTIVES), flush=True)
    return dict(baselines=baselines, known=fixed, robust=table)


def train(root):
    parent = json.loads(Path("dates-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in parent["source"].items()) and
            digest("dates-data.json") == parent["inputs"], "frozen parent")
    (root/"clocks").mkdir(mode=0o700, exist_ok=True)
    items = dict(choices())
    with ProcessPoolExecutor(max_workers=3) as pool:
        result = dict(zip(items, pool.map(solve, items.items()), strict=True))
    return dict(parent=digest("dates-freeze.json"), models=result,
                source={k: digest(k) for k in ("CLOCK.md", "clock_fit.py", "clock_opt.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("clock-freeze.json"), train(Path(os.environ["AV_CACHE"])))
