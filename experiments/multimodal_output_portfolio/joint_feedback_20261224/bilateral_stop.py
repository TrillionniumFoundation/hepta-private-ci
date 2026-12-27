"""Estimate one common stopping rule per three trained seeds, using paid calibration snapshots only."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np

from audience_bank import load
from audience_data import read
from audience_transport import Coupling
from audience_utility import classify
from av_data import digest, dump, weights
from bilateral import BODIES
from bilateral_live import lock
from clock_game import Calendar
from exit_fit import dates
from exit_tree import POLICY, CONSTANT
from joint_dates import SEEDS
from resource_opt import require


def groups():
    for spec in product(BODIES, ("fixed", "adaptive"), ("full", "joint")):
        yield "_".join(spec)


def inputs(root, stage):
    d = load(root, stage)
    raw = read(root, stage)
    require(np.array_equal(d["ids"], raw["ids"]), "performer alignment")
    law = Coupling(raw["votes"], weights(d["ids"]))
    snap = json.loads(Path("bilateral-"+stage+"-live.json").read_bytes())
    require(all(digest(k) == v for k, v in snap["sources"].items()) and snap["stage"] == stage, "receipts")
    return law, d, snap["models"]


def paths(root, stage, name, law, d, records):
    runs, info = [], []
    for seed in SEEDS:
        key = f"{name}_{seed}"
        file = root/"bilateral"/(stage+"-"+key+".npz")
        require(digest(file) == records[key]["trace"], "outputs")
        with np.load(file, allow_pickle=False) as z:
            out, ledger = z["out"], z["receipts"]
        price, scores = dates(law, out, ledger, d["y"], d["scale"])
        _, metrics = classify(out, d["y"], d["scale"])
        for j, tag in enumerate(("frame", "energy", "motion")):
            scores[tag] = metrics["physical"][:, :, j]
            scores[tag+"_brier"] = metrics["brier"][:, :, j]
        runs.append(price)
        info.append(scores)
    return runs, info


def training_choices(weights, name):
    plans = []
    for seed in SEEDS:
        rec = weights[f"{name}_{seed}"]["metrics"]["48"]
        k = rec["choice"]
        require(k in range(len(POLICY)), "trained policy")
        plans.append(int(k))
    return plans


def solve(name):
    runs, _ = paths(ROOT, "cal", name, LAW, PANEL, RECORD)
    tree = Calendar(LAW, PANEL["dist"], runs, PANEL["ids"], True)
    constant = tree.solve(True)
    choice = tree.solve()
    require(choice["lower"] <= constant["upper"]+1.e-10, "rule class")
    test = tree.solve(plan=choice["support"])
    require(test["lower"] <= choice["upper"]+1.e-10 and test["upper"] >= choice["lower"]-1.e-10,
            "verification")
    learned = training_choices(WEIGHTS, name)
    print(name, choice["support"], round(choice["ce"][0], 7), flush=True)
    return name, dict(tree=choice, constant=constant, train=learned, checked=[test["lower"], test["upper"]])


def sources():
    return {k: digest(k) for k in ("bilateral_stop.py", "bilateral-cal-live.json",
            "bilateral-freeze.json", "clock_game.py", "exit_fit.py", "nested_game.py",
            "audience-cal-bank.json", "audience_utility.py")}


def locked():
    book = json.loads(Path("bilateral-stop.json").read_bytes())
    require(book["sources"] == sources() and book["models"].keys() == set(groups())
            and book["rows"] == 512, "calibrated decisions")
    return book["models"]


def run(root):
    global LAW, PANEL, RECORD, ROOT, WEIGHTS
    ROOT = root
    WEIGHTS = lock()
    LAW, PANEL, RECORD = inputs(root, "cal")
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        models = dict(pool.map(solve, groups()))
    return dict(rows=len(LAW.w), cells=len(LAW.index), sources=sources(), models=models)


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("bilateral-stop.json"), run(Path(os.environ["AV_CACHE"])))
