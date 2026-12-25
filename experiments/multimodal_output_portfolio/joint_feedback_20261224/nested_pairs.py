"""Compare policies under one joint response law, without subtracting unrelated adverse values."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path
from av_data import digest, dump
from exit_eval import contrast
from exit_tree import Exit
from nested_game import coefficients, mixture
from nested_eval import alternatives, lock
from nested_fit import LABELS, cases
from nested_band import Band
from guarded_vote_fit import data
from resource_opt import require
import numpy as np


def assess(job):
    name, fee, change = job
    runs = [z[0] for z in RUNS[name]]
    model = Band(LAW, HISTORY, runs, fee, coefficients(change))
    plans = alternatives(FIT[str(fee)][name], change)
    old = SCORE[str(fee)][name]["adaptive" if change else "fixed"]
    ref = plans["optimal"]
    values = {}
    for key, candidate in plans.items():
        if key == "optimal":
            continue
        row = model.compare(ref, candidate)
        diff = old["differences"][key]
        require(row["lower"] <= diff[0]+1.e-9 and diff[1] <= row["upper"]+1.e-9,
                "separate worst values within paired range")
        if not change and not row["exact_tie"]:
            base = Exit(LAW, HISTORY, np.mean(runs, 0), fee)
            exact = contrast(LAW, base.forecast(mixture(ref)), base.forecast(mixture(candidate)))
            require(max(abs(row[z]-exact[z]) for z in ("lower", "independent", "upper")) < 1.e-9,
                    "direct Dinkelbach reduction")
        values[key] = row
    print(name, fee, change, *(round(values["transferred"][k], 7) for k in ("lower", "upper")), flush=True)
    return name, fee, change, values


def run(root):
    global LAW, HISTORY, RUNS, FIT, SCORE
    FIT = lock()
    src = json.loads(Path("nested-results.json").read_bytes())
    require(all(digest(k) == v for k, v in src["sources"].items()), "previous evaluation")
    SCORE = src["models"]
    LAW, HISTORY, RUNS = data(root, "outer")
    results = {fee: {k: {} for k in LABELS} for fee in FIT}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for name, fee, change, record in pool.map(assess, cases()):
            results[str(fee)][name]["adaptive" if change else "fixed"] = record
    return dict(rows=len(LAW.w), models=results, sources={k: digest(k) for k in (
        "nested_pairs.py", "nested_band.py", "test_band.py", "nested-results.json", "nested_eval.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("nested-pairs.json"), run(Path(os.environ["AV_CACHE"])))
