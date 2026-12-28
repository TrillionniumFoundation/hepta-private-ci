"""Equal-person and stressed calibration. Refit after removing each calibration performer."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np
from audience_data import read
from audience_transport import Coupling
from av_data import digest, dump, weights
from av_opt import ETA
from clock_game import Calendar
from exit_fit import LABELS
from nested_eval import lock
from nested_game import mixture
from resource_opt import require
from guarded_vote_fit import data

MODES = {"now": (False, 0.), "late": (True, 0.), "now_stress": (False, .5), "late_stress": (True, .5)}


def sources():
    return {k: digest(k) for k in ("CLOCK_REVIEW.md", "clock_game.py", "test_clock_game.py", "viewer_clock_fit.py",
            "nested_game.py", "nested-freeze.json", "guarded_vote_fit.py", "audience-cal-bank.json",
            "audience-live.json", "audience_transport.py")}


def subset(model, mask):
    people = SOURCE["ids"][mask]
    law = Coupling(SOURCE["votes"][mask], weights(people))
    history = HISTORY[mask]
    values = [r[0][mask[LAW.parent]] for r in RUNS[model]]
    require(all(v.shape == (len(law.index), 4) for v in values), "atom identities")
    return law, history, values, people


def optimize(tree):
    a = tree.solve(True)
    b = tree.solve(False)
    require(a["upper"]+1.e-10 >= b["lower"], "menu")
    return dict(constant=a, tree=b)


def solve(job):
    name, mode = job
    deferred, radius = MODES[mode]
    tree = Calendar(LAW, HISTORY, [s[0] for s in RUNS[name]], SOURCE["ids"], deferred, radius)
    row = optimize(tree)
    if mode == "now":
        for k, s in row.items():
            ref = ORIGINAL[name]["adaptive"][k]
            require(abs(s["upper"]-ref["upper"]) < 1.e-9 and s["support"] == ref["support"], "old model")
    print(name, mode, len(row["tree"]["support"]), row["tree"]["steps"], flush=True)
    return name, mode, row


def exclude(job):
    name, i = job
    actors = SOURCE["ids"]
    out = actors == np.unique(actors)[i]
    train = subset(name, ~out)
    test = subset(name, out)
    results = {}
    for mode in ("now", "late"):
        later, radius = MODES[mode]
        row = optimize(Calendar(*train, later, radius))
        held = Calendar(*test, later, radius)
        values = held.policy(held.moments(held.law.means))[0]
        seq = [mixture(row[k]["support"]) for k in ("tree", "constant")]
        gain = float(np.log((seq[1] @ values)/(seq[0] @ values))/ETA)
        gap = max(t["gap"] for t in row.values())
        results[mode] = (seq, gain, gap)
    return name, results


def aggregate(log, original):
    require(len(log) == 8, "all exclusions")
    gains = np.array([v[1] for v in log])
    x = np.array([v[0] for v in log])
    ref = np.stack([mixture(original[k]["support"]) for k in ("tree", "constant")])
    moved = abs(x-ref).sum(2)*.5
    return dict(wins=int((gains > 1.e-10).sum()), losses=int((gains < -1.e-10).sum()),
                mean=float(gains.mean()), minimum=float(gains.min()), maximum=float(gains.max()),
                median=float(np.median(gains)), changed=(moved > 1.e-9).sum(0).tolist(),
                variation=moved.mean(0).tolist(), max_gap=max(r[2] for r in log),
                policies=[len(np.unique(np.round(x[:, k], 10), axis=0)) for k in range(2)])


def run(root):
    global SOURCE, HISTORY, LAW, RUNS, ORIGINAL
    ORIGINAL = lock()["0"]
    SOURCE = read(root, "cal")
    LAW, HISTORY, RUNS = data(root, "cal")
    table = {k: {} for k in LABELS}
    reviews = {k: {tag: [] for tag in ("now", "late")} for k in LABELS}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for k, mode, result in pool.map(solve, product(LABELS, MODES)):
            table[k][mode] = result
        for i, (name, reports) in enumerate(pool.map(exclude, product(LABELS, range(8)))):
            for mode, v in reports.items():
                reviews[name][mode].append(v)
            if (i+1)%8 == 0:
                print("held out", i+1, flush=True)
    checks = {k: {mode: aggregate(rows, table[k][mode]) for mode, rows in val.items()}
              for k, val in reviews.items()}
    return dict(rows=len(LAW.w), sources=sources(), models=table, exclusions=checks, fits=240)


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("clock-fit-freeze.json"), run(Path(os.environ["AV_CACHE"])))
