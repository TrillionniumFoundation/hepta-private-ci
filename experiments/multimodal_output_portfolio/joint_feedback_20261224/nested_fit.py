"""Conditional risk and common viewer uncertainty. Calibrate only on the eight earlier performers."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump
from exit_fit import LABELS
from exit_tree import CONSTANT
from nested_game import problem
from resource_opt import require
from guarded_vote_fit import data

CHARGES = (0, 1)


def sources():
    return {k: digest(k) for k in ("NESTED.md", "nested_fit.py", "nested_game.py", "test_nested.py",
            "exit_fit.py", "exit_tree.py", "guarded_vote_fit.py", "audience_transport.py", "audience-live.json",
            "audience-cal-bank.json")}


def cases():
    return product(LABELS, CHARGES, (False, True))


def fit(job):
    name, fee, change = job
    tree = problem(LAW, HISTORY, [s[0] for s in RUNS[name]], fee, change)
    result = {}
    for restricted, key in ((True, "constant"), (False, "tree")):
        row = tree.solve(restricted)
        check = tree.solve(plan=row["support"])
        require(row["lower"] <= check["upper"]+1.e-10 and check["lower"] <= row["upper"]+1.e-10,
                "feasible policy")
        row["evaluated"] = [check["lower"], check["upper"]]
        result[key] = row
    require(result["tree"]["lower"] <= result["constant"]["upper"]+1.e-10 and
            all(k in CONSTANT for k, _ in result["constant"]["support"]), "menus")
    print(name, fee, change, row["steps"], len(row["support"]), "%.8g" % row["gap"], flush=True)
    return name, fee, change, result


def run(root):
    global LAW, HISTORY, RUNS
    LAW, HISTORY, RUNS = data(root, "cal")
    table = {str(fee): {k: {} for k in LABELS} for fee in CHARGES}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for name, fee, change, result in pool.map(fit, cases()):
            table[str(fee)][name]["adaptive" if change else "fixed"] = result
    return dict(models=table, rows=len(LAW.w), cells=len(LAW.index), sources=sources())


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("nested-freeze.json"), run(Path(os.environ["AV_CACHE"])))
