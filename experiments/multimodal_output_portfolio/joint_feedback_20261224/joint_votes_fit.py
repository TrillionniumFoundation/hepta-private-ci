"""A common versus separate initial-information policy with global empirical bounds."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import os
from pathlib import Path
import time
import numpy as np

from audience_bank import load
from audience_data import read
from av_data import digest, dump, weights
from debit import UNIT
from joint_dates import SEEDS
from joint_votes import ORDER, Problem, payload, solve, take
from resource_opt import require


def inputs(root, stage, include=False):
    snap = json.loads(Path("audience-live.json").read_bytes())
    require(all(digest(k) == v for k, v in snap["sources"].items()), "native record")
    d = load(root, stage)
    source = read(root, stage)
    n = len(d["ids"])
    content = np.empty((n, 3, 4, len(ORDER), 378))
    qty = np.empty((n, 3, 4, len(ORDER), 4), dtype=np.int64)
    for j, name in enumerate(ORDER):
        for i, seed in enumerate(SEEDS):
            key = name if name.startswith("lookup") else f"{name}_{seed}"
            path = root/"audience"/(stage+"-live-"+key+".npz")
            require(snap["panels"][stage]["models"][key]["trace"] == digest(path), "receipt")
            with np.load(path, allow_pickle=False) as f:
                content[:, i, :, j] = f["out"]
                qty[:, i, :, j] = f["receipts"][:, :, :4]
    data = payload(content, qty/UNIT, d["y"], d["scale"], source["votes"],
                   weights(d["ids"]), d["matched"][:, 0])
    if include:
        return data, content, qty, d
    return data


def tasks():
    for block, law, width in product(("single", "split", "joint"), ("independent", "robust"), (4, 8)):
        yield f"{block}_{law}_{width}", (block, law, width)


def fit(data, spec):
    block, law, width = spec
    robust = law == "robust"
    p = Problem(data, block != "single", width, robust)
    if block == "split":
        sub = [solve(Problem(take(data, data["group"] == k), False, width, robust)) for k in (0, 1)]
        x = [q["x"][0] for q in sub]
    else:
        sub = [solve(p)]
        x = sub[0]["x"]
    v = p.evaluate(np.array(x))[0]
    if block != "split":
        require(sub[0]["lower"] <= v["upper"]+1.e-10
                and v["value"] <= sub[0]["upper"]+1.e-10, "fitted value")
    return dict(x=x, prices=sub, pooled=v)


def job(entry):
    key, spec = entry
    start = time.perf_counter()
    result = fit(CAL, spec)
    result["seconds"] = time.perf_counter()-start
    print(key, "%.8f" % result["pooled"]["upper"], max(r["steps"] for r in result["prices"]),
          "%.2g" % max(r["ratio_gap"] for r in result["prices"]), round(result["seconds"], 2), flush=True)
    return key, result


def run(root):
    import multiprocessing as mp
    global CAL
    CAL = inputs(root, "cal")
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        result = dict(pool.map(job, list(tasks())))
    for tag, (block, law, width) in tasks():
        if block == "joint":
            lo = result[tag]["prices"][0]["lower"]
            for alt in ("single", "split"):
                require(lo <= result[tag.replace("joint", alt)]["pooled"]["upper"]+1.e-10, "joint class")
        if width == 8 and block != "split":
            require(result[tag]["prices"][0]["lower"] <= result[tag[:-1]+"4"]["pooled"]["upper"]+1.e-10,
                    "expanded menus")
    return dict(models=result, order=ORDER, cases=len(CAL["law"].w), cells=len(CAL["law"].index),
                initial=np.bincount(CAL["group"].astype(int)).tolist(), sources={k: digest(k) for k in (
        "JOINT_VOTES.md", "joint_votes_fit.py", "joint_votes.py", "audience-live.json",
        "audience-cal-bank.json", "audience_transport.py", "audience_utility.py",
        "audience_data.py", "audience_bank.py", "test_joint_votes.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("joint-votes-freeze.json"), run(Path(os.environ["AV_CACHE"])))
