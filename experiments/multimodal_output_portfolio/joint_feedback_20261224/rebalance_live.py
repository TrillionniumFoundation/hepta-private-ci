"""Causal rebalancing with a virtual neural ledger and one live, Q24-debited portfolio."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time
import numpy as np
import torch

from audience_data import dates, read
from audience_live import decode_text
from audience_utility import SPANS, check
from av_data import digest, dump
from bilateral import tasks
from bilateral_live import Runtime, lock
from dates_native import CHARGE
from dates_opt import FEES
from debit import PRICES, UNIT, reserve
from joint_dates import SEEDS
from native_debit import ELF
from rebalance_domain import Domain
from rebalance_fit import BODIES, METHODS, sources
from rebalance_stream import Proposal, generate, observe
from resource_opt import require


def freeze():
    d = json.loads(Path("rebalance-freeze.json").read_bytes())
    require(d["sources"] == sources() and all(set(d["models"][b]) == set(METHODS) for b in BODIES), "freeze")
    return d["models"]


class Control:
    def __init__(self, spec):
        d = Domain(spec["mode"])
        self.table = d.validate(np.array(spec["x"], float).ravel())
        self.shares = np.floor(self.table[:, :, :5]*UNIT).astype(np.int64)
        extra, root = self.shares[:, :, :4].sum(1), self.shares[:, 0, 4]
        require((extra+root[:, None]).max() <= UNIT and
                (extra @ PRICES+15*root).max() <= 15*UNIT, "reserved supply")
        self.enabled = self.table[:, :, 5].astype(bool)
        self.stop = self.enabled.sum(1)-1

    def step(self, t, history, original):
        # The missing future bits only address a representative of this common observable prefix.
        index = history << (3-t)
        require(self.enabled[index, t].all(), "request after stopping")
        row = self.shares[index, t]
        return row[:, :4]+row[:, 4:5]*original//UNIT, self.stop[index] == t

    def trace(self, prior, proposals, original, history):
        full = history[:, -1]
        q = self.shares[full]
        order = q[:, :, :4]+q[:, :, 4:5]*original//UNIT
        want = self.table[full]
        requested = want[:, :, :4]+want[:, :, 4:5]*(original/UNIT)
        delta = requested*UNIT-order
        require(delta.min() >= -1.e-8 and delta.max() < 3.+1.e-8, "Q24 error")
        amount = (order @ PRICES).cumsum(1)
        when = np.minimum(np.arange(4), self.stop[full, None])
        remain = 16*UNIT-amount-(FEES[when]*UNIT).astype(np.int64)
        require(remain.min() >= 0 and order.min() >= 0 and order.sum(1).max() <= UNIT, "prefix feasibility")
        out = np.empty_like(proposals)
        err = 0.
        for j, (l, r) in enumerate(SPANS):
            v = proposals[:, :, l:r]-prior[l:r]
            out[:, :, l:r] = prior[l:r]+np.cumsum(order[:, :, j:j+1]/UNIT*v, 1)
            ref = prior[l:r]+np.cumsum(requested[:, :, j:j+1]*v, 1)
            err = max(err, float(abs(out[:, :, l:r]-ref).max()))
        check(out)
        return out, order, remain, when, err


def execute(engine, net, table, n, get, expiry):
    """Only call get() for still active rows. expiry() is called after the current order settles."""
    active = np.arange(n)
    proposal = Proposal(engine, net, n)
    held = np.zeros((n, 4), dtype=np.int64)
    money = np.full(n, 15*UNIT)
    out = np.broadcast_to(engine.prior, (n, 378)).copy()
    ledger = np.full((n, 4, 5), -1, dtype=np.int64)
    delivery = np.full(n, -1)
    remaining = UNIT
    for t, end in enumerate(dates()):
        remaining -= CHARGE[t]
        offer, nominal, node = proposal.step(get(active.copy(), proposal.first, end))
        amount, quit_now = table.step(t, node, nominal)
        receipts = [reserve(engine.debit, h, a, c) for h, a, c in
                    zip(held.tolist(), amount.tolist(), money.tolist(), strict=True)]
        require(None not in receipts, "actual debit")
        held, money = (np.asarray(v) for v in zip(*receipts))
        ledger[active, t] = np.column_stack((amount, money+remaining))
        for j, (l, r) in enumerate(SPANS):
            out[active, l:r] += amount[:, j:j+1]/UNIT*(offer[:, l:r]-engine.prior[l:r])
        forced = expiry(active.copy(), t)
        require(forced.shape == node.shape and forced.dtype == np.bool_, "due")
        done = forced | quit_now
        delivery[active[done]] = t
        if done.all():
            check(out)
            return out, delivery, ledger
        keep = ~done
        active, held, money = (v[keep] for v in (active, held, money))
        proposal.restrict(keep)
    raise RuntimeError("unresolved order")


def replay(engine, net, table, raw, deadline):
    seen, revealed = np.zeros(len(raw), int), np.zeros(len(raw), int)
    def read_next(i, l, r):
        require((seen[i] == l).all() and (revealed[i] <= deadline).all(), "prefix read")
        seen[i] = r
        return raw[i, l:r]
    def due(i, t):
        require((revealed[i] == t).all() and t <= deadline, "deadline")
        revealed[i] += 1
        return np.full(len(i), t == deadline)
    out, end, log = execute(engine, net, table, len(raw), read_next, due)
    require(np.array_equal(end+1, revealed) and np.array_equal(seen, np.array(dates())[end]), "read budget")
    return out, end, log


def panel(root, stage):
    if stage in ("cal", "outer"):
        d = read(root, stage)
        return d["x"], d["ids"]
    from rav_reader import load
    require(stage in ("rav0", "rav1"), "corpus")
    d, _ = load(Path(os.environ["RAV_ROOT"]))
    ix = d["t"] == int(stage[-1])
    return d["x"][ix], d["ids"][ix]


def evaluate(job):
    body, seed = job
    key = generate(body, seed)
    engine = Runtime(ROOT, IMAGE, BOOK)
    net = engine.fetch(key, dict(tasks())[key])
    recordings = OBS
    batches = [observe(engine, net, recordings[i:i+96]) for i in range(0, len(recordings), 96)]
    hist, c, q, _, _ = (np.concatenate(v) for v in zip(*batches))
    file = ROOT/"rebalance"/(STAGE+"-"+key+".npz")
    if STAGE in ("outer", "cal"):
        inputs = json.loads(Path(f"rebalance-{STAGE}-inputs.json").read_bytes())
        require(all(digest(k) == v for k, v in inputs["sources"].items()) and
                inputs["models"][key]["trace"] == digest(file), "source panel")
        with np.load(file, allow_pickle=False) as z:
            require(np.array_equal(z["proposals"], c) and np.array_equal(z["amounts"], q), "same proposals")
    else:
        np.savez(file, proposals=c, amounts=q, history=hist)
    model = {}
    for tag, spec in RULES[body].items():
        table = Control(spec)
        out, order, remain, when, err = table.trace(engine.prior, c, q, hist)
        require(err < 12./UNIT+1.e-12, "continuous discrepancy")
        peak = 0.
        deliveries = np.zeros(4, int)
        old = engine.calls
        changes = 0
        start = time.perf_counter()
        for t in range(4):
            for i in range(0, len(hist), 96):
                ix = slice(i, i+96)
                x = recordings[ix]
                draft, end, log = replay(engine, net, table, x, t)
                require(np.array_equal(end, when[ix, t]), "stopping")
                deliveries += np.bincount(end, minlength=4)
                valid = np.arange(4) <= end[:, None]
                ref = out[ix][np.arange(len(x)), end]
                changes += int((decode_text(ref) != decode_text(draft)).sum())
                peak = max(peak, float(abs(ref-draft).max()))
                require((log[~valid] == -1).all() and np.array_equal(log[:, :, :4][valid], order[ix][valid])
                        and np.array_equal(log[:, :, 4][valid], remain[ix][valid]), "paid commitments")
        steps = int(deliveries @ np.arange(1, 5))
        require(peak < 1.e-10 and changes == 0 and engine.calls-old == 4*steps, "live fidelity")
        model[tag] = dict(deliveries=deliveries.tolist(), steps=steps, calls=engine.calls-old,
                          windows=int(deliveries @ dates()), error=peak, changed=changes,
                          continuous_error=err, seconds=time.perf_counter()-start)
        print(STAGE, key, tag, steps, flush=True)
    return key, dict(plans=model, proposals=digest(file))


def run(root, image, stage):
    global ROOT, IMAGE, OBS, STAGE, RULES, BOOK
    torch.set_num_threads(1)
    ROOT, IMAGE, STAGE = root, image, stage
    RULES, BOOK = freeze(), lock()
    OBS, ids = panel(root, stage)
    source = ["rebalance_live.py", "rebalance-freeze.json", "rebalance_stream.py",
              "native_debit.py", "audience_network.py", "exit_live.py", "debit.py"]
    if stage in ("outer", "cal"):
        source.append("rebalance-"+stage+"-inputs.json")
    else:
        source.extend(["rav_reader.py", "RAV_TRANSFER.md"])
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        entries = dict(pool.map(evaluate, [(b, s) for s in SEEDS for b in BODIES]))
    stats = [z for d in entries.values() for z in d["plans"].values()]
    return dict(stage=stage, n=len(OBS), actors=len(np.unique(ids)), payments=sum(r["calls"] for r in stats),
                served=sum(sum(r["deliveries"]) for r in stats), elf=ELF, models=entries,
                sources={k: digest(k) for k in source})


if __name__ == "__main__":
    os.umask(0o077)
    stage = sys.argv[2]
    dump(Path(f"rebalance-{stage}-live.json"), run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]), stage))
