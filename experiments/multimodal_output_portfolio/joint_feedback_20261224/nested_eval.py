"""Assess all frozen choices under both criteria. Never tune the fee or policy on these scores."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from exit_eval import forecast
from exit_tree import CONSTANT, Exit
from nested_fit import LABELS, cases, sources
from nested_game import mixture, problem
from resource_opt import require
from guarded_vote_fit import data


def lock():
    training = json.loads(Path("nested-freeze.json").read_bytes())
    require(training["rows"] == 512 and training["sources"] == sources(), "training")
    return training["models"]


def alternatives(row, change):
    key = "adaptive" if change else "fixed"
    trained = row[key]
    return dict(continue_all=[[int(CONSTANT[-1]), 1.]],
                constant=trained["constant"]["support"], optimal=trained["tree"]["support"],
                independent=[[trained["tree"]["choice"], 1.]],
                transferred=row["fixed" if change else "adaptive"]["tree"]["support"])


def compare(job):
    name, fee, change = job
    samples = RUNS[name]
    tree = problem(LAW, HISTORY, [s[0] for s in samples], fee, change)
    raw = Exit(LAW, HISTORY, np.mean([s[0] for s in samples], 0), fee)
    info = {k: np.mean([s[1][k] for s in samples], 0) for k in samples[0][1]}
    menu = alternatives(FIT[str(fee)][name], change)
    cache = {}
    values = {}
    for item, plan in menu.items():
        k = str(plan)
        if k not in cache:
            r = tree.solve(plan=plan)
            cost, measures = forecast(raw, {"support": plan}, info)
            if not change:
                require(abs(LAW.expected(cost)-r["independent"]) < 1.e-10, "fixed rate mean")
                bound = LAW.maximize(cost)[0]
                require(bound["value"] <= r["upper"]+1.e-10 and r["lower"] <= bound["upper"]+1.e-10,
                        "fixed rate worst")
            cache[k] = dict(**r, scores=measures)
        values[item] = cache[k]
    gains = {}
    root = values["optimal"]
    for other, row in values.items():
        if other == "optimal":
            continue
        same = np.array_equal(mixture(root["support"]), mixture(row["support"]))
        lo = 0. if same else root["ce"][0]-row["ce"][1]
        hi = 0. if same else root["ce"][1]-row["ce"][0]
        gains[other] = [lo, hi]
    print(name, fee, change, "%.8f" % gains["transferred"][0], flush=True)
    return name, fee, change, dict(values=values, differences=gains)


def run(root):
    global LAW, HISTORY, RUNS, FIT
    FIT = lock()
    LAW, HISTORY, RUNS = data(root, "outer")
    results = {fee: {k: {} for k in LABELS} for fee in FIT}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for name, fee, change, record in pool.map(compare, cases()):
            results[str(fee)][name]["adaptive" if change else "fixed"] = record
    return dict(rows=len(LAW.w), cells=len(LAW.index), models=results,
                sources={k: digest(k) for k in ("nested_eval.py", "nested-freeze.json",
                         "audience-outer-bank.json", "exit_eval.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("nested-results.json"), run(Path(os.environ["AV_CACHE"])))
