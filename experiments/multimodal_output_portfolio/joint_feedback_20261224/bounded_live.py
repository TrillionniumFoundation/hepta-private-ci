"""Realize the new holdings and deadlines against the already pinned private proposal bank."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import torch

from av_data import digest, dump
from audience_live import decode_text
from audience_data import dates
from bilateral import tasks
from bilateral_live import Runtime, lock
from bounded_market import BODIES, KINDS, frozen
from debit import UNIT
from joint_dates import SEEDS
from native_debit import ELF
from rebalance_eval import CORPORA, public_external
from rebalance_live import Control, panel, replay
from rebalance_price import get
from rebalance_stream import generate
from resource_opt import require


def inputs(root, stage, body):
    old = json.loads(Path(f"rebalance-{stage}-live.json").read_bytes())
    require(all(digest(k) == v for k, v in old["sources"].items()) and old["elf"] == ELF, "parent")
    d = public_external(root, stage, body, old) if stage.startswith("rav") else get(root, stage, body)
    return d


def execute(job):
    global SERVER
    stage, body = job
    if SERVER is None:
        SERVER = Runtime(ROOT, IMAGE, BOOK)
    engine = SERVER
    d = inputs(ROOT, stage, body)
    x, actors = panel(ROOT, stage)
    require(np.array_equal(actors, d["ids"]) and abs(d["prior"]-engine.prior).max() < 1.e-12, "panel")
    result = {}
    for i, seed in enumerate(SEEDS):
        name = generate(body, seed)
        net = engine.fetch(name, dict(tasks())[name])
        for k, row in FIT[body].items():
            table = Control(row)
            out, order, remain, when, diff = table.trace(engine.prior, d["c"][:, i], d["q"][:, i], d["history"])
            require(diff <= 12./UNIT+1.e-12, "Q24 content")
            err = 0.
            calls = engine.calls
            start = time.monotonic()
            served = np.zeros(4, int)
            for t in range(4):
                for first in range(0, len(x), 96):
                    ix = slice(first, first+96)
                    draft, last, log = replay(engine, net, table, x[ix], t)
                    valid = np.arange(4) <= last[:, None]
                    require(np.array_equal(last, when[ix, t]) and np.array_equal(order[ix][valid],
                            log[:, :, :4][valid]) and np.array_equal(remain[ix][valid], log[:, :, 4][valid])
                            and (log[~valid] == -1).all(), "live")
                    expect = out[ix][np.arange(len(last)), last]
                    err = max(err, float(abs(draft-expect).max()))
                    require(np.array_equal(decode_text(expect), decode_text(draft)), "actual letters")
                    served += np.bincount(last, minlength=4)
            elapsed = time.monotonic()-start
            steps = int(served @ np.arange(1, 5))
            require(engine.calls-calls == 4*steps and err <= 1.e-10, "charged")
            result[f"{k}_{seed}"] = dict(served=served.tolist(), calls=4*steps, steps=steps,
                    windows=int(served @ dates()), error=err, continuous_error=diff, seconds=elapsed)
        print(stage, body, seed, flush=True)
    return stage, body, result


def run(root, image):
    global ROOT, IMAGE, BOOK, SERVER, FIT
    torch.set_num_threads(1)
    FIT = frozen()
    ROOT, IMAGE, BOOK, SERVER = root, image, lock(), None
    jobs = list(product(reversed(CORPORA), BODIES))
    output = {k: {} for k in CORPORA}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for stage, body, record in pool.map(execute, jobs):
            output[stage][body] = record
    calls = sum(item["calls"] for d in output.values() for rec in d.values() for item in rec.values())
    served = sum(sum(item["served"]) for d in output.values() for rec in d.values() for item in rec.values())
    return dict(panels=output, elf=ELF, calls=calls, served=served, sources={k: digest(k) for k in (
          "bounded_live.py", "bounded-freeze.json", "rebalance_live.py", "rebalance_eval.py",
          *(f"rebalance-{k}-live.json" for k in CORPORA))})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("bounded-live.json"), run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1])))
