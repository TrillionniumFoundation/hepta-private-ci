"""Paid output and time-allocation controls for priced and tangent channels."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import torch
import exchange_live as live
from av_data import identity, dump, digest
from boundary_fit import read_fit, saved, restore, tasks, fast
from filtered_data import load
from filtered_live import NAMES, associations
from native_circulate import ELF as RECEIVE, bind as accept
from native_debit import ELF, bind as issue
from resource_opt import require


def sources(stage):
    return {k: digest(k) for k in ("boundary_live.py", "boundary-fits.json", "boundary_fit.py", "boundary_model.py",
                 "exchange_live.py", "exchange_book.py", "filtered_live.py", "native_circulate.py", "native_debit.py",
                 "circulate-build.json", "debit-build.json", f"exchange-{stage}-live.json",
                 f"spoken-{stage}-panel.json")}


def work(job):
    name, _ = job
    torch.set_num_threads(1)
    start = time.monotonic()
    model = restore(ROOT, name, BASE, FIT)
    arrays, counts = live.evaluate(model, "exchange", DATA, LABELS, issue(DEBIT), accept(CIRCUIT))
    arrays["ids"] = DATA["ids"]
    arrays["preference"] = PREFERENCE
    np.savez(ROOT/"boundary"/f"{STAGE}-{name}.npz", **arrays)
    log = dict(counts=counts, seconds=time.monotonic()-start, arrays=identity(arrays))
    print(name, counts["on"]["gap"], log["seconds"], flush=True)
    return name, log


def run(root, stage, bank, circuit, workers=5):
    global ROOT, BASE, FIT, STAGE, DEBIT, CIRCUIT, DATA, LABELS, PREFERENCE
    from filtered_data import history
    from filtered_market import mix
    torch.set_num_threads(1)
    ROOT, STAGE, DEBIT, CIRCUIT = root, stage, bank, circuit
    BASE, FIT = saved(), read_fit()
    stamp = sources(stage)
    fast.binary()
    fast.constants()
    live.STATS, live.DESIGN = BASE["stats"], BASE["design"]
    DATA = load(root, stage)
    LABELS = associations(DATA)
    PREFERENCE = mix(history(DATA["x"], live.DESIGN["cuts"])).mean(1)
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as pool:
        records = dict(pool.map(work, tasks()))
    require(stamp == sources(stage) and len(records) == 30, "identity")
    return dict(sources=stamp, n=len(LABELS), stage=stage, names=list(NAMES), workers=workers,
               debit=ELF, receiver=RECEIVE, fits=records)


if __name__ == "__main__":
    os.umask(0o077)
    stage, bank, circuit = sys.argv[1:]
    require(stage in ("dev", "test"), "stage")
    dump(Path(f"boundary-{stage}-live.json"), run(Path(os.environ["GRID_ROOT"]), stage, Path(bank), Path(circuit)))
