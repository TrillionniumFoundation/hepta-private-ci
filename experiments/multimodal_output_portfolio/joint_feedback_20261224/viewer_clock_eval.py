"""Compare frozen action rules with a fixed evaluator clock and fixed actor weights outside training."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np
from audience_data import read
from av_data import digest, dump
from av_opt import ETA
from viewer_clock_fit import sources
from clock_game import Calendar
from exit_eval import forecast
from exit_fit import LABELS
from exit_tree import CONSTANT, Exit
from resource_opt import require
from guarded_vote_fit import data


def lock():
    r = json.loads(Path("clock-fit-freeze.json").read_bytes())
    require(r["sources"] == sources() and r["fits"] == 240, "calibration")
    return r["models"]


def assess(job):
    name, late = job
    runs = [s[0] for s in RUNS[name]]
    tree = Calendar(LAW, HISTORY, runs, ACTORS, late)
    base = Exit(LAW, HISTORY, np.mean(runs, 0), 0)
    meta = {k: np.mean([s[1][k] for s in RUNS[name]], 0) for k in RUNS[name][0][1]}
    current = "late" if late else "now"
    other = "now" if late else "late"
    menu = FIT[name]
    offer = dict(tree=menu[current]["tree"]["support"], constant=menu[current]["constant"]["support"],
                 stress=menu[current+"_stress"]["tree"]["support"],
                 stress_constant=menu[current+"_stress"]["constant"]["support"],
                 transfer=menu[other]["tree"]["support"],
                 keep=[[int(CONSTANT[-1]), 1.]])
    values, cache = {}, {}
    for label, plan in offer.items():
        if str(plan) not in cache:
            v = tree.solve(plan=plan)
            _, score = forecast(base, {"support": plan}, meta)
            cache[str(plan)] = dict(ce=v["ce"], support=plan, gap=v["gap"], steps=v["steps"],
                known=float(-np.log(v["independent"])/ETA), scores=score)
        values[label] = cache[str(plan)]
    compare = {}
    for a, b in (("tree", "constant"), ("tree", "keep"), ("tree", "transfer"), ("stress", "tree"),
                 ("stress", "constant"), ("stress", "stress_constant")):
        lo, hi = values[a]["ce"], values[b]["ce"]
        compare[a+"__"+b] = [lo[0]-hi[1], lo[1]-hi[0]]
    if not late:
        old = NESTED[name]["adaptive"]["values"]
        for k, src in (("tree", "optimal"), ("constant", "constant"), ("keep", "continue_all")):
            require(max(abs(x-y) for x, y in zip(old[src]["ce"], values[k]["ce"])) < 1.e-9, "old score")
    print(name, current, *(round(1.e6*v[0], 2) for v in compare.values()), flush=True)
    return name, current, dict(values=values, differences=compare)


def run(root):
    global LAW, HISTORY, RUNS, FIT, NESTED, ACTORS
    FIT = lock()
    NESTED = json.loads(Path("nested-results.json").read_bytes())["models"]["0"]
    ACTORS = read(root, "outer")["ids"]
    LAW, HISTORY, RUNS = data(root, "outer")
    results = {k: {} for k in LABELS}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for k, tag, row in pool.map(assess, product(LABELS, (False, True))):
            results[k][tag] = row
    for v in results.values():
        a, b = (v[k]["values"]["keep"]["ce"] for k in ("now", "late"))
        require(max(abs(x-y) for x, y in zip(a, b)) < 1.e-9, "untruncated clock")
    return dict(models=results, rows=len(LAW.w), sources={k: digest(k) for k in (
        "viewer_clock_eval.py", "clock-fit-freeze.json", "nested-results.json", "audience-outer-bank.json")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("clock-fit-results.json"), run(Path(os.environ["AV_CACHE"])))
