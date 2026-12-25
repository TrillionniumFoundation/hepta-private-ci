"""Optimize only with the same four previously observed calibration people."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
from pathlib import Path
import time
import torch
from av_data import dump, digest
from cushion import procedure, Pool, EPS, TOL
from exchange_fit import saved
from filtered_data import load
from resource_opt import require
from switching_fit import BODIES, sources as former
from switching_market import build


def sources():
    return former() | {k: digest(k) for k in ("CUSHION.md", "cushion.py", "cushion_fit.py", "test_cushion.py",
            "switching-plans.json", "switching-dev-scores.json", "boundary-dev-scores.json")}


def one(body):
    start = time.monotonic()
    m = Pool(build(ROOT, PANEL, FIT, body))
    result = procedure(m, body)
    result["seconds"] = time.monotonic()-start
    return body, result


def run(root):
    global ROOT, PANEL, FIT
    torch.set_num_threads(1)
    ROOT, PANEL, FIT = root, load(root, "dev"), saved()
    old = sources()
    with ProcessPoolExecutor(3, mp_context=mp.get_context("fork")) as pool:
        rows = dict(pool.map(one, BODIES))
    require(old == sources(), "fixed sources")
    return dict(n=len(PANEL["ids"]), sources=old, schedules=rows, eps=EPS, tolerance=TOL)


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("cushion-plans.json"), run(Path(os.environ["GRID_ROOT"])))
