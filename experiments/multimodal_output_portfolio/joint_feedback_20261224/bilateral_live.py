"""Execute the trained signed controller on real prefixes and bind all Q24 receipts before calibration."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time
import numpy as np
import torch

from audience_allocate import tables
from audience_bank import forecasters, load, read_meta
from audience_data import read
from audience_live import Stream, decode_text
from audience_network import batch, evaluate
from audience_utility import check
from av_data import digest, dump
from bilateral import model, tasks
from bilateral_fit import sources
from dates_opt import FEES
from debit import UNIT, PRICES
from joint_dates_check import replay
from native_debit import bind, ELF
from resource_opt import require
from roll_bank import pinned


def lock():
    book = json.loads(Path("bilateral-freeze.json").read_bytes())
    require(book["sources"] == sources() and book["pinned"] == pinned()
            and book["models"].keys() == dict(tasks()).keys(), "all weights")
    return book["models"]


class Runtime(Stream):
    def __init__(self, root, image, book):
        self.root = root
        self.fn, self.calls = bind(image), 0
        self.prior, self.models = forecasters(read(root, "train"))
        train = load(root, "train")
        self.scale, self.norm = train["scale"], train["norm"]
        self.cuts = read_meta("train")["cuts"]
        self.tables = tables(root)
        self.fixed, self.networks = {}, {}
        self.book = book

    def debit(self, *args):
        self.calls += 1
        return self.fn(*args)

    def fetch(self, key, spec):
        path = self.root/"bilateral"/(key+".pt")
        require(digest(path) == self.book[key]["weights"], "network")
        m = model(spec, self.scale, self.tables["lookup_neutral_single"])
        m.load_state_dict(torch.load(path, map_location="cpu", weights_only=True), strict=True)
        self.networks = {key: (m.eval(), True)}
        return m


def measure(job):
    global ENGINE
    key, spec = job
    if ENGINE is None:
        ENGINE = Runtime(ROOT, IMAGE, BOOK)
    engine = ENGINE
    net = engine.fetch(key, spec)
    before = engine.calls
    panel = PANEL
    x = RAW
    _, origin, request, *_ = evaluate(net, batch(panel))
    plan = np.floor(request*UNIT).astype(np.int64)
    start = time.perf_counter()
    paths = [replay(engine, key, x[i:i+96], 3) for i in range(0, len(x), 96)]
    elapsed = time.perf_counter()-start
    out, bill = [np.concatenate(q) for q in zip(*paths)]
    check(out)
    paid = bill[:, :, :4]
    require((paid >= 0).all() and paid.sum(1).max() <= UNIT and
            np.array_equal(bill[:, :, 4], 16*UNIT-(paid @ PRICES).cumsum(1)-(FEES*UNIT).astype(np.int64))
            and bill[:, :, 4].min() >= 0, "paid Q24")
    require(np.array_equal(plan[:, 0], paid[:, 0]), "same starting decision")
    for end in range(3):
        for i in range(0, len(x), 71):
            draft, receipts = replay(engine, key, x[i:i+71], end)
            a = out[i:i+71, :end+1]
            require(abs(draft-a).max() < 1.e-10 and np.array_equal(receipts, bill[i:i+71, :end+1])
                    and np.array_equal(decode_text(draft), decode_text(a)), "no suffix")
    calls = engine.calls-before
    require(calls == 40*len(x), "single book at every cutoff")
    file = ROOT/"bilateral"/(STAGE+"-"+key+".npz")
    np.savez(file, out=out, receipts=bill)
    metrics = dict(trace=digest(file), calls=calls, seconds=elapsed,
                   changed=int((decode_text(out) != decode_text(origin)).sum()),
                   units=int(abs(plan-paid).max()), content_error=float(abs(out-origin).max()),
                   minimum_cash=int(bill[:, :, 4].min()))
    print(STAGE, key, "%.4g" % metrics["content_error"], metrics["changed"], flush=True)
    return key, metrics


def run(root, image, stage):
    global PANEL, RAW, BOOK, ROOT, IMAGE, ENGINE, STAGE
    torch.set_num_threads(1)
    require(stage in ("cal", "outer"), "panel")
    ROOT, IMAGE, ENGINE, STAGE = root, image, None, stage
    BOOK = lock()
    if stage == "outer":
        from bilateral_stop import locked
        locked()
    PANEL = load(root, stage)
    RAW = read(root, stage)["x"]
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        records = dict(pool.map(measure, tasks()))
    return dict(stage=stage, rows=len(RAW), models=records, elf=ELF, sources={k: digest(k) for k in (
        "bilateral_live.py", "bilateral-freeze.json", "audience_live.py", "native_debit.py",
        "joint_dates_check.py", "audience-"+stage+"-bank.json", "audience-"+stage+".json")})


if __name__ == "__main__":
    os.umask(0o077)
    report = run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]), sys.argv[2])
    dump(Path("bilateral-"+sys.argv[2]+"-live.json"), report)
