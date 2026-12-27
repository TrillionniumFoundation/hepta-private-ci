"""Actual native frozen transfer. One-way reads, paid deadlines and independent order replay."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from itertools import product
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import torch

from audience_data import dates
from audience_live import decode_text
from av_data import digest, dump, identity
from bilateral import tasks
from bilateral_live import Runtime, lock
from bounded_market import frozen
from dates_opt import FEES
from debit import UNIT
from fallback_live import replay
from fallback_offer import Reader, ARMS, BODIES
from joint_dates import SEEDS
from native_debit import ELF
from rebalance_live import Control
from rebalance_stream import generate, observe
from rebalance_price import probability
from resource_opt import require
from spoken_offers import load
from spoken_panel import fetch, confirm, sources as panel_sources
from spoken_risk import NAMES, prices, merge
from spoken_source import SPLIT, references


def sources(stage):
    names = ("spoken_run.py", "spoken_risk.py", "spoken_offers.py", "fallback_live.py", "fallback_offer.py",
             "bounded-freeze.json", "bounded_market.py", "rebalance_live.py", "rebalance_stream.py",
             "native_debit.py", "debit-build.json", "bilateral-freeze.json", "bilateral_live.py",
             "SPOKEN_ROBUST.md", f"spoken-{stage}-offers.json", f"spoken-{stage}-panel.json")
    return panel_sources() | {k: digest(k) for k in names}


def account(eng, net, table, reader, x, truth):
    # Generate the complete shadow trace for audit only. The delivery function never receives it.
    audits = [observe(eng, net, x[j:j+96])[:3] for j in range(0, len(x), 96)]
    h, c, q = (np.concatenate(rows) for rows in zip(*audits))
    p = probability(h)
    shadow = []
    for label in ARMS:
        updated = reader.trace(label, x, c)
        out, orders, rest, when, gap = table.trace(eng.prior, updated, q, h)
        require(gap < 12./UNIT+1.e-12, "unit error")
        shadow.append(out)
    begin = time.monotonic()
    before = eng.calls
    served = np.zeros(4, int)
    forecast = np.zeros((len(ARMS), len(x), 4, len(NAMES)))
    error = 0.
    observed = np.zeros((4, 3), int)
    for expiry in range(4):
        for start in range(0, len(x), 96):
            ix = slice(start, start+96)
            draft, last, ledger, flags = replay(eng, net, reader, table, x[ix], expiry)
            n = len(last)
            rows = np.arange(n)
            mask = np.arange(4) <= last[:, None]
            require(np.array_equal(when[ix, expiry], last) and
                    np.array_equal(ledger[:, :, :4][mask], orders[ix][mask]) and
                    np.array_equal(ledger[:, :, 4][mask], rest[ix][mask]) and (ledger[~mask] == -1).all()
                    and not flags[~mask].any(), "actual charge")
            served += np.bincount(last, minlength=4)
            observed += flags.sum(0)
            # Dates retain the same fixed utility clock, even for a portfolio delivered earlier.
            # Money left includes observation fees still unused. Remove the latter from production debit.
            paid = 16.-ledger[rows, last, 4]/UNIT
            prod = (paid-FEES[last])/16.
            require(prod.min() >= 0. and prod.max() <= 15./16., "production")
            charge = (prod+FEES[last])/256.
            for j, audit in enumerate(shadow):
                ref = audit[start+rows, last]
                error = max(error, float(abs(ref-draft[j]).max()))
                require(np.array_equal(decode_text(ref), decode_text(draft[j])), "ordered delivery")
                forecast[j, ix, expiry] = prices(draft[j], truth[ix], charge, p[ix, expiry], eng.scale)
    elapsed = time.monotonic()-begin
    calls = eng.calls-before
    require(calls == len(ARMS)*4*int(served @ np.arange(1, 5)) and error < 1.e-10, "replay")
    require(np.array_equal(forecast[..., 4], np.broadcast_to(forecast[:1, :, :, 4], forecast[..., 4].shape)),
            "cash parity")
    return forecast, p, dict(calls=calls, seconds=elapsed, error=error, served=served, observed=observed)


def path(root, stage, i, b):
    return root/f"replay-{stage}-{i:02}-{b}.npz"


def work(job):
    global ENGINE
    i, body = job
    if ENGINE is None:
        ENGINE = Runtime(AV, IMAGE, BOOK)
    data, meta = fetch(ROOT, i, REFS)
    control = Control(TABLE[body]["adaptive"])
    result = []
    info = []
    probabilities = []
    for seed in SEEDS:
        name = generate(body, seed)
        net = ENGINE.fetch(name, dict(tasks())[name])
        reader = Reader(CACHE, body, seed)
        r, p, stats = account(ENGINE, net, control, reader, data["x"], data["y"])
        probabilities.append(p)
        result.append(r)
        info.append(stats)
    for k in range(1, 3):
        require(np.array_equal(probabilities[k], probabilities[0]) and
                np.array_equal(info[k]["served"], info[0]["served"]), "same policy clock")
    output = merge(np.stack(result, 2))
    pack = dict(scores=output, probability=p.mean(1))
    summary = dict(calls=sum(row["calls"] for row in info), seconds=sum(row["seconds"] for row in info),
             error=max(row["error"] for row in info), served=sum(row["served"] for row in info),
             observed=sum(row["observed"] for row in info))
    np.savez(path(ROOT, STAGE, i, body), **pack, arrays=identity(pack), source=STAMP)
    print("paid", i, body, meta["paired"], summary["calls"], flush=True)
    return i, body, summary


def run(root, av, stage, image, workers):
    global ROOT, AV, STAGE, IMAGE, BOOK, REFS, CACHE, TABLE, ENGINE, STAMP
    torch.set_num_threads(1)
    ROOT, AV, STAGE, IMAGE = root, av, stage, image
    ENGINE, TABLE, REFS, CACHE, BOOK = None, frozen(), references(root), load(root, stage), lock()
    panel = confirm(root, stage)
    src = sources(stage)
    from hashlib import sha256
    STAMP = sha256(json.dumps(src, sort_keys=True).encode()).hexdigest()
    records = {b: [] for b in BODIES}
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as pool:
        for i, body, info in pool.map(work, product(SPLIT[stage], BODIES)):
            records[body].append(info)
    out = {}
    for b, record in records.items():
        served = sum(r["served"] for r in record)
        calls = sum(r["calls"] for r in record)
        require(served.sum() == panel["counts"]["paired"]*12 and
                calls == int(4*len(ARMS)*(served @ np.arange(1, 5))), "native totals")
        out[b] = dict(served_per_arm=served.tolist(), calls=calls, deliveries=int(serve_sum(served)),
                   max_error=max(r["error"] for r in record), seconds=sum(r["seconds"] for r in record),
                   triggered=sum(r["observed"] for r in record).tolist())
    return dict(elf=ELF, arms=ARMS, source=STAMP, sources=src, stage=stage, models=out)


def serve_sum(served):
    return len(ARMS)*served.sum()


if __name__ == "__main__":
    os.umask(0o077)
    stage = sys.argv[1]
    out = run(Path(os.environ["GRID_ROOT"]), Path(os.environ["AV_CACHE"]), stage, Path(sys.argv[2]), int(sys.argv[3]))
    print(dump(Path(f"spoken-{stage}-live.json"), out))
