"""Common unshifted criterion for frozen policies chosen under different preferences."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump
from bilateral_stop import groups, inputs, locked, paths
from exit_eval import forecast
from exit_tree import CONSTANT, Exit
from level_game import CURVES, Level
from level_fit import brief, sources
from resource_opt import require


def assess(name):
    runs, info = paths(ROOT, "outer", name, LAW, PANEL, RECORDS)
    history = PANEL["dist"]
    base = Exit(LAW, history, np.mean(runs, 0), 0)
    meta = {k: np.mean([s[k] for s in info], 0) for k in info[0]}
    output = {}
    for steep in CURVES:
        q = Level(LAW, history, runs, PANEL["ids"], steep)
        rows = FIT[name][f"{steep}_0.0"]
        plans = {k: rows[k]["support"] for k in ("tree", "constant")}
        plans.update(keep=[[int(CONSTANT[-1]), 1.]], exponential=STANDARD[name]["tree"]["support"],
                     shifted=FIT[name][f"{steep}_0.5"]["tree"]["support"])
        values, cache = {}, {}
        for key, plan in plans.items():
            entry = str(plan)
            if entry not in cache:
                v = brief(q.solve(plan=plan))
                _, scores = forecast(base, {"support": plan}, meta)
                scores.pop("ce")  # forecast's convenience value uses the constant exponential criterion
                cache[entry] = dict(**v, scores=scores)
            values[key] = cache[entry]
        compare = {}
        a = values["tree"]["ce"]
        for key, v in values.items():
            if key != "tree":
                b = v["ce"]
                compare[key] = [a[0]-b[1], a[1]-b[0]]
        output[str(steep)] = dict(values=values, differences=compare)
    print(name, *(round(z[0]*1.e6, 3) for z in output["1.5"]["differences"].values()), flush=True)
    return name, output


def run(root):
    global LAW, PANEL, RECORDS, ROOT, FIT, STANDARD
    ROOT = root
    STANDARD = locked()
    doc = json.loads(Path("level-freeze.json").read_bytes())
    FIT = doc["models"]
    require(doc["sources"] == sources() and doc["rows"] == 512 and FIT.keys() == set(groups()), "freeze")
    LAW, PANEL, RECORDS = inputs(root, "outer")
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        result = dict(pool.map(assess, groups()))
    return dict(rows=len(LAW.w), cells=len(LAW.index), models=result, sources={k: digest(k) for k in
          ("level_eval.py", "level-freeze.json", "bilateral-outer-live.json", "audience-outer-bank.json",
           "exit_eval.py", "exit_tree.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("level-results.json"), run(Path(os.environ["AV_CACHE"])))
