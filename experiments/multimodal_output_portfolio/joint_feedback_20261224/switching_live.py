"""Causal HIA virtual exchanges, one physical budget, independent target-side repricing."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch

from av_data import dump, digest, identity
from debit import UNIT, PRICES
from exchange import LOT
from exchange_book import Book, stream
from exchange_fit import saved, restore, SEEDS
from exchange_live import collapse
from filtered_data import bit, history, load
from filtered_live import score, associations, NAMES
from filtered_market import Market
from native_circulate import ELF as CIRCLE, bind as rotate
from native_debit import ELF, bind as debit
from resource_opt import require
from switching import feasible, settle, receive, ERROR
from switching_fit import BODIES, MODES, sources as training
from switching_market import paths
from verify_ewt import read


class Routed(Book):
    def __init__(self, model, n, pay, move, q, cuts):
        super().__init__(model, "exchange", n, pay, move)
        require(q.dtype == np.int64 and feasible(q.ravel()/UNIT, False, 0.), "prefix flow")
        self.flow = q.reshape(8, 8)
        self.cuts = cuts
        self.codes = np.zeros(n, int)
        self.states = [self.orders]
        self.nominal = np.zeros((n, 4), np.int64)
        self.units = np.zeros_like(self.nominal)
        self.error = []

    def decide(self, t, signal):
        if t < 3:
            self.codes = bit(self.codes, self.seen, self.cuts[t])
            children = []
            for parent in self.states:
                self.orders = parent.copy()
                self.redistribute(t, signal)
                children.extend((parent, self.orders))
            self.states = children
        # Use an arbitrary zero suffix after today's last available bit.
        # Prefix-flow equalities make the induced masses independent of the suffix.
        m = self.flow[self.codes << max(2-t, 0)].reshape(self.count, len(self.states), -1).sum(2)
        self.nominal += np.einsum("nj,jnk->nk", m, np.stack([s[:, t] for s in self.states]))
        change = settle(self.nominal, self.units, self.plan[t].sum())
        self.units += change
        d = np.maximum(self.units*UNIT-self.nominal, 0).sum(1).max()/UNIT
        require((self.units <= self.plan.sum(0)).all() and d <= ERROR[t], "partial accuracy")
        self.error.append(float(d))
        if t == 3:
            require((self.units == self.plan.sum(0)).all(), "terminal")
        return change*(16//np.asarray(PRICES))


def sources(stage):
    return {k: digest(k) for k in ("switching_live.py", "switching-plans.json", "switching_market.py",
              "switching_fit.py", "switching.py", "exchange_book.py", "exchange_live.py", "filtered_live.py",
              f"exchange-{stage}-live.json", f"spoken-{stage}-panel.json", "native_circulate.py",
              "circulate-build.json", "native_debit.py", "debit-build.json")}


def prior(name):
    with np.load(ROOT/"exchanges"/f"{STAGE}-{name}.npz", allow_pickle=False) as archive:
        pack = dict(archive)
    require(identity(pack) == EARLIER["results"][name]["arrays"] and np.array_equal(pack["ids"], PANEL["ids"]),
            "historical")
    return pack


@torch.inference_mode()
def work(job):
    body, seed = job
    start = time.monotonic()
    torch.set_num_threads(1)
    name = f"{body}_exchange_risk_{seed}"
    model = restore(ROOT, name, FIT)
    plan = PLANS[body]
    folder = ROOT/"exchanges"
    issues = debit(DEBIT), rotate(RECEIVER)
    n = len(PANEL["x"])
    orders, q, v, base = paths(model, PANEL["x"], PANEL["colors"])
    m = Market(PANEL, q[:, None], v[:, None], DESIGN, STATS["prior"])
    codes = history(PANEL["x"], DESIGN["cuts"])[:, :3]
    previous = prior(name)
    require(np.array_equal(previous["preference"], m.p.mean(1)), "same utility")
    rec = {}
    gap = 0.
    for toggle, old in ((0, "off"), (7, "on")):
        amount = orders[:, toggle]*LOT/PRICES
        loss, _, y, _ = m.losses(amount)
        gap = max(gap, float(abs(loss[:, 0].mean(1)-previous[old][:, :4]).max()),
                  float(abs(y[:, 0].mean(1)+previous[old][:, 5]).max()))
    require(gap < 1.e-8, "same gate endpoints")
    scores = dict(ids=PANEL["ids"], preference=m.p.mean(1))
    for mode in MODES:
        t0 = time.monotonic()
        flow = np.array(plan[mode]["q24"], dtype=np.int64)
        theory, error = receive(flow/UNIT, orders, base, codes)
        amount = theory*LOT/PRICES
        truth, fee, reward, _ = m.losses(amount)
        raw = np.empty((4, n, len(NAMES)))
        calls = moves = nonzero = 0
        worst = 0.
        deviation = np.zeros(4)
        for j in range(0, n, 256):
            sl = slice(j, j+256)
            x = PANEL["x"][sl]
            engine = Routed(model, len(x), *issues, flow, DESIGN["cuts"])
            targets = {k: PANEL[k][sl] for k in ("text", "y")}
            for t, delivery in enumerate(stream(engine, lambda a, b: x[:, a:b])):
                require(np.array_equal(delivery["ledger"][:, :t+1, :4], amount[sl, :t+1]*UNIT) and
                        (delivery["ledger"][:, t+1:] == -1).all() and
                        np.isnan(delivery["q"][:, t+1:]).all() and
                        np.array_equal(delivery["color"], PANEL["colors"][sl, t]) and
                        np.array_equal(delivery["first"], PANEL["first"][sl]), "online")
                raw[t, sl] = score(delivery, targets, LABELS[sl], m.p[sl, t], m.scales)
            calls += engine.calls
            moves += engine.moves
            nonzero += engine.nonzero
            deviation = np.maximum(deviation, engine.error)
        actual = raw.transpose(1, 0, 2)
        worst = max(float(abs(actual[:, :, :4]-truth[:, 0]).max()),
                    float(abs(actual[:, :, 4]-fee).max()), float(abs(actual[:, :, 5]+reward[:, 0]).max()))
        require(worst < 1.e-8 and np.array_equal(deviation, error), "reprice")
        require(calls == n*16 and moves == n*84, "shared virtual paths")
        scores[mode] = collapse(raw)
        rec[mode] = dict(calls=calls, moves=moves, changed=int(nonzero), discrepancy=worst,
                         bound=error, seconds=time.monotonic()-t0)
        print(name, mode, worst, rec[mode]["seconds"], flush=True)
    np.savez(folder/f"routed-{STAGE}-{name}.npz", **scores)
    return name, dict(models=rec, arrays=identity(scores), endpoints=gap, seconds=time.monotonic()-start)


def run(root, stage, bank, receiver, workers=4):
    global ROOT, STAGE, DEBIT, RECEIVER, STATS, DESIGN, FIT, EARLIER, PLANS, PANEL, LABELS
    torch.set_num_threads(1)
    ROOT, STAGE, DEBIT, RECEIVER = root, stage, bank, receiver
    stamp = sources(stage)
    FIT = saved()
    STATS, DESIGN = FIT["stats"], FIT["design"]
    EARLIER = read(f"exchange-{stage}-live.json")
    plans = read("switching-plans.json")
    require(plans["sources"] == training(), "policy manifest")
    PLANS = plans["schedules"]
    PANEL = load(root, stage)
    LABELS = associations(PANEL)
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as pool:
        logs = dict(pool.map(work, [(body, i) for i in SEEDS for body in BODIES]))
    require(sources(stage) == stamp, "locked reports")
    return dict(stage=stage, n=len(LABELS), names=list(NAMES), debit=ELF, receiver=CIRCLE, sources=stamp,
                models=logs, workers=workers)


if __name__ == "__main__":
    os.umask(0o077)
    stage, bank, receiver = sys.argv[1:]
    require(stage in ("dev", "test"), "stage")
    dump(Path(f"switching-{stage}-live.json"), run(Path(os.environ["GRID_ROOT"]), stage, Path(bank), Path(receiver)))
