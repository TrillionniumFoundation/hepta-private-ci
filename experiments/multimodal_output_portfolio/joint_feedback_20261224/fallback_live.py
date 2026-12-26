"""Seven offers with separate Q24 payments and one common causal stream of observations."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
from audience_data import dates
from audience_live import decode_text
from audience_utility import SPANS, check
from av_data import digest, dump
from bilateral import tasks
from bilateral_live import Runtime, lock
from bounded_live import inputs
from bounded_market import frozen
from dates_native import CHARGE
from debit import UNIT, reserve
from fallback_offer import ARMS, BODIES, HOLDINGS, Reader, load
from joint_dates import SEEDS
from native_debit import ELF
from rebalance_eval import CORPORA
from rebalance_live import Control, panel
from rebalance_stream import Proposal, generate
from resource_opt import require


def deliver(engine, model, reader, table, n, read, due):
    """The seven action alternatives share observations, not money."""
    active = np.arange(n)
    k = len(ARMS)
    live = Proposal(engine, model, n)
    held = np.zeros((k, n, 4), dtype=np.int64)
    left = np.full((k, n), 15*UNIT)
    end = np.full(n, -1)
    log = np.full((n, 4, 5), -1, dtype=np.int64)
    draft = np.broadcast_to(engine.prior, (k, n, 378)).copy()
    exposure = np.zeros((n, 4, 3), bool)
    reserve_cost = UNIT
    for t, last in enumerate(dates()):
        reserve_cost -= CHARGE[t]
        offer, original, history = live.step(read(active.copy(), live.first, last))
        amount, stop = table.step(t, history, original)
        info = reader.inspect(live.chunks)
        exposure[active, t] = np.column_stack((info[1], info[3], info[4]))
        orders = amount.tolist()
        for j, tag in enumerate(ARMS):
            current = reader.edit(tag, live.chunks, offer, info)
            bills = [reserve(engine.debit, a, q, v) for a, q, v in
                     zip(held[j].tolist(), orders, left[j].tolist(), strict=True)]
            require(None not in bills, "native")
            held[j], left[j] = zip(*bills)
            for m, (l, r) in enumerate(SPANS):
                draft[j, active, l:r] += amount[:, m:m+1]/UNIT*(current[:, l:r]-engine.prior[l:r])
        require((held == held[:1]).all() and (left == left[:1]).all(), "distinct matched payments")
        log[active, t] = np.column_stack((amount, left[0]+reserve_cost))
        forced = due(active.copy(), t)
        require(forced.shape == stop.shape and forced.dtype == bool, "expiry")
        done = forced | stop
        end[active[done]] = t
        if done.all():
            check(draft)
            return draft, end, log, exposure
        active, held, left = active[~done], held[:, ~done], left[:, ~done]
        live.restrict(~done)
    raise RuntimeError("delivery not reached")


def replay(engine, model, reader, table, raw, deadline):
    count = len(raw)
    at = np.zeros(count, int)
    charged = np.zeros(count, int)
    def read(i, a, b):
        require((at[i] == a).all() and (charged[i] <= deadline).all(), "read")
        at[i] = b
        return raw[i, a:b]
    def due(i, t):
        require((charged[i] == t).all() and t <= deadline, "clock")
        charged[i] += 1
        return np.full(len(i), t == deadline)
    result = deliver(engine, model, reader, table, count, read, due)
    end = result[1]
    require(np.array_equal(charged, end+1) and np.array_equal(at, np.array(dates())[end]), "causal stop")
    return result


def execute(job):
    global ENGINE
    stage, body = job
    if ENGINE is None:
        ENGINE = Runtime(ROOT, IMAGE, BOOK)
    eng = ENGINE
    d = inputs(ROOT, stage, body)
    x, people = panel(ROOT, stage)
    require(np.array_equal(people, d["ids"]) and abs(eng.prior-d["prior"]).max() < 1.e-12, "identity")
    models = {}
    for s, seed in enumerate(SEEDS):
        name = generate(body, seed)
        net = eng.fetch(name, dict(tasks())[name])
        reader = Reader(CACHE, body, seed)
        for h in HOLDINGS:
            book = Control(FIT[body][h])
            cols = []
            for tag in ARMS:
                c = reader.trace(tag, x, d["c"][:, s])
                y, order, rest, when, gap = book.trace(eng.prior, c, d["q"][:, s], d["history"])
                require(gap <= 12./UNIT+1.e-12, "rounding")
                cols.append(y)
            expected = np.stack(cols)
            old = eng.calls
            begin = time.monotonic()
            diff = 0.
            serve = np.zeros(4, int)
            shown = np.zeros((4, 3), int)
            for t in range(4):
                for first in range(0, len(x), 96):
                    ix = slice(first, first+96)
                    drafts, last, receipt, obs = replay(eng, net, reader, book, x[ix], t)
                    mask = np.arange(4) <= last[:, None]
                    require(np.array_equal(last, when[ix, t]) and (receipt[~mask] == -1).all() and
                            np.array_equal(order[ix][mask], receipt[:, :, :4][mask]) and
                            np.array_equal(rest[ix][mask], receipt[:, :, 4][mask]) and not obs[~mask].any(), "logs")
                    target = expected[:, first+np.arange(len(last)), last]
                    diff = max(diff, float(abs(target-drafts).max()))
                    require(np.array_equal(decode_text(target), decode_text(drafts)), "symbol choice")
                    serve += np.bincount(last, minlength=4)
                    shown += obs.sum(0)
            elapsed = time.monotonic()-begin
            ticks = int(serve @ np.arange(1, 5))
            calls = 4*ticks*len(ARMS)
            require(eng.calls-old == calls and diff < 1.e-10, "audit")
            models[f"{h}_{seed}"] = dict(served_per_arm=serve.tolist(), observed=shown.tolist(),
                    calls=calls, deliveries=len(ARMS)*int(serve.sum()), difference=diff, seconds=elapsed)
        print(stage, body, seed, flush=True)
    return stage, body, models


def run(root, image):
    global ROOT, IMAGE, ENGINE, BOOK, CACHE, FIT
    ROOT, IMAGE, ENGINE, BOOK, FIT = root, image, None, lock(), frozen()
    CACHE = load(Path(os.environ["EWT_ROOT"]))
    torch.set_num_threads(1)
    panels = {stage: {} for stage in CORPORA}
    jobs = [(s, b) for s in ("rav0", "rav1", "outer", "cal") for b in BODIES]
    with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as pool:
        for s, b, row in pool.map(execute, jobs):
            panels[s][b] = row
    totals = {k: sum(v[k] for g in panels.values() for m in g.values() for v in m.values())
              for k in ("calls", "deliveries")}
    return dict(panels=panels, totals=totals, elf=ELF, arms=ARMS,
                sources={k: digest(k) for k in ("fallback-offer.json", "fallback_live.py", "fallback_offer.py",
                  "bounded-freeze.json", "bounded-live.json", "rebalance_live.py", "rebalance_stream.py",
                  "bounded_live.py", "debit.py", "native_debit.py")})


if __name__ == "__main__":
    dump(Path("fallback-live.json"), run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1])))
