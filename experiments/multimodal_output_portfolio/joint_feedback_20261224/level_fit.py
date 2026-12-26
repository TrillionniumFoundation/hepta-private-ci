"""Refit only delivery choices on the calibration panel under two absolute-risk curves."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import os
import multiprocessing as mp
from pathlib import Path

from av_data import digest, dump
from bilateral_stop import groups, inputs, locked, paths
from level_game import CURVES, Level
from resource_opt import require


def sources():
    return {k: digest(k) for k in ("LEVEL.md", "level_game.py", "level_fit.py", "test_level.py",
                "bilateral-stop.json", "bilateral_stop.py", "clock_game.py", "nested_game.py",
                "bilateral-cal-live.json")}


def brief(v):
    return {k: z for k, z in v.items() if k != "trace"} | dict(
        max_residual=max(z[6] for z in v["trace"]), max_transport=max(z[5] for z in v["trace"]),
        max_restricted=max(z[4] for z in v["trace"]))


def level_job(name):
    runs, _ = paths(ROOT, "cal", name, LAW, PANEL, RECORDS)
    curves = {}
    for steep, shift in product(CURVES, (0., .5)):
        q = Level(LAW, PANEL["dist"], runs, PANEL["ids"], steep, shift)
        a, b = q.solve(), q.solve(True)
        require(a["lower"] <= b["upper"]+1.e-10, "nested policies")
        curves[f"{steep}_{shift}"] = dict(tree=brief(a), constant=brief(b))
    print(name, *(r["tree"]["steps"] for r in curves.values()), flush=True)
    return name, curves


def run(root):
    global ROOT, LAW, PANEL, RECORDS
    ROOT = root
    locked()
    LAW, PANEL, RECORDS = inputs(root, "cal")
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        models = dict(pool.map(level_job, groups()))
    return dict(rows=len(LAW.w), models=models, sources=sources())


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("level-freeze.json"), run(Path(os.environ["AV_CACHE"])))
