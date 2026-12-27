"""Execute the grammar book with actual HIA debits. The order process receives prefixes only."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import torch
from scipy.special import logsumexp
from av_data import digest, dump, identity, weights
from bounded_risk import curve, PRIMARY
from dates_native import CHARGE
from dates_opt import FEES
from debit import UNIT, PRICES, reserve
from filtered_data import (DATES, ALL, SIMPLE, PHYS, SEEDS, load, simple, opening, bit,
                            uniform, spelling, estimates, parameters, restore)
from filtered_market import Market, mix
from filtered_solve import sources as fit_sources, design
from native_debit import ELF, bind
from rebalance_live import Control
from rebalance_price import RISK
from resource_opt import require
from syntax_eval import LABELS, probability_scores, associations
from syntax_law import grammar, factors
from verify_ewt import read

NAMES = ("text", "image", "energy", "motion", "cost", "negative_return", "bounded", "exp_log",
         *LABELS[:-3], "buy_text", "buy_image", "buy_energy", "buy_motion", "stop", "production")


def manifest(stage):
    return fit_sources() | {k: digest(k) for k in ("filtered-plans.json", "filtered_live.py", "native_debit.py",
           "dates_native.py", "rebalance_live.py", "syntax_eval.py", "debit-build.json",
           "syntax_model.py", "syntax_law.py", f"spoken-{stage}-panel.json")}


class Executor:
    def __init__(self, cash, stats, design, model, body):
        self.debit, self.prior, self.cuts = cash, np.array(stats["prior"]), design["cuts"]
        self.model, self.body = model, body
        self.calls = 0

    def pay(self, *args):
        self.calls += 1
        return self.debit(*args)

    @torch.inference_mode()
    def quote(self, x):
        first, color = grammar().visible(x[..., :27].argmax(2))
        if self.body in SIMPLE:
            return first, color, uniform(color), simple(x, self.prior, self.body)
        z, a = self.model(torch.from_numpy(x))
        return first, color, factors(z[:, -1].numpy(), color), a[:, -1].numpy()

    def issue(self, table, n, get, due):
        """Observe, buy, then learn whether to deliver. Terminated rows are never queried."""
        active = np.arange(n)
        h, seen = np.zeros(n, int), None
        held = np.zeros((n, 4), dtype=np.int64)
        cash = np.full(n, 15*UNIT)
        receipts = np.full((n, 4, 5), -1, dtype=np.int64)
        stop = np.full(n, -1, dtype=int)
        first, color = np.zeros(n, int), np.zeros((n, 4), bool)
        offers = np.full((n, 4, 43), np.nan)
        left = UNIT
        for t, end in enumerate(DATES):
            new = get(active.copy(), 0 if t == 0 else DATES[t-1], end)
            seen = new if t == 0 else np.concatenate((seen, new), 1)
            require(seen.shape == (len(active), end, 179), "observed prefix")
            if not t:
                origin = opening(seen, self.prior)
                draft = origin.copy()
            h = bit(h, seen, self.cuts[t])
            k, allowed, q, v = self.quote(seen)
            first[active], color[active], offers[active, t] = k, allowed, q
            amount, leave = table.step(t, h, np.zeros_like(held))
            bills = [reserve(self.pay, before, order, money) for before, order, money in
                     zip(held.tolist(), amount.tolist(), cash.tolist(), strict=True)]
            require(None not in bills, "reservation")
            held, cash = (np.asarray(y) for y in zip(*bills))
            left -= CHARGE[t]
            receipts[active, t] = np.column_stack((amount, left+cash))
            for j, (a, b) in enumerate(PHYS, 1):
                draft[active, a:b] += (amount[:, j:j+1]/UNIT)*(v[:, a:b]-origin[active, a:b])
            expires = due(active.copy(), t)
            require(expires.shape == leave.shape and expires.dtype == np.bool_, "expiry signal")
            done = leave | expires
            stop[active[done]] = t
            if done.all():
                require(stop.min() >= 0, "finished")
                return dict(ledger=receipts, last=stop, first=first, color=color, q=offers, draft=draft)
            active, held, cash, h, seen = (a[~done] for a in (active, held, cash, h, seen))
        raise ValueError("unresolved")


def replay(engine, table, x, deadline):
    n = len(x)
    seen, told = np.zeros(n, int), np.zeros(n, int)
    def get(i, left, right):
        require((seen[i] == left).all() and (told[i] <= deadline).all(), "read")
        seen[i] = right
        return x[i, left:right]
    def due(i, t):
        require((told[i] == t).all() and t <= deadline, "revealed")
        told[i] += 1
        return np.full(len(i), t == deadline)
    record = engine.issue(table, n, get, due)
    end = record["last"]
    require(np.array_equal(told, end+1) and np.array_equal(seen, np.array(DATES)[end]), "no extra reads")
    return record


def judge(record, data, labels):
    """The evaluator alone gets the target. Never read a proposal to the right of the paid cut."""
    t, k = record["last"], record["first"]
    scores = np.empty((len(t), len(LABELS)-3))
    for last in np.unique(t):
        for word in np.unique(k):
            idx = np.flatnonzero((t == last) & (k == word))
            if not len(idx):
                continue
            a = record["ledger"][idx, :last+1, 0]/UNIT
            offers = record["q"][idx, :last+1]
            law = spelling(word, a, offers, record["color"][idx])
            scores[idx] = probability_scores(word, law, data["text"][idx], labels[idx])
    return scores


def score(record, data, labels, p, scales, previous=None):
    n, last, logs = len(p), record["last"], record["ledger"]
    at = np.arange(n)
    order = np.maximum(logs[..., :4], 0).sum(1)/UNIT
    paid = 16.-logs[at, last, 4]/UNIT
    production = order @ PRICES
    require(np.array_equal(paid, production+FEES[last]), "payment")
    charge = (production/16.+FEES[last])/256.
    key = None
    if not order[:, 0].any():
        # Cache only by visible text and ordered targets within this evaluation batch.
        key = (record["first"].tobytes(), record["color"].tobytes(), labels.tobytes())
    if key is not None and previous is not None and key in previous:
        text = previous[key]
    else:
        text = judge(record, data, labels)
        if key is not None and previous is not None:
            previous[key] = text
    out = record["draft"]
    mse = [((out[:, a:b]-data["y"][:, a:b])**2).mean(1) for a, b in PHYS]
    loss = np.column_stack((text[:, 0], *mse))/scales
    y = 1.-loss.sum(1)/8.-loss.max(1)/2.-charge
    m = curve(y, p, PRIMARY)[0]
    lo, hi = RISK
    log = np.logaddexp(np.log((1.-p)/lo)-lo*y, np.log(p/hi)-hi*y)
    metrics = np.column_stack((loss, charge, -y, m, log, text, order, last+1, production))
    require(metrics.shape == (n, len(NAMES)) and np.isfinite(metrics).all(), "valuation")
    return metrics


def audit(book, m, panel, engine, j, expiry, control, labels, cached):
    """Independent simultaneous settlement plus live receipts for each sample."""
    leaf = m.leaf
    plan = control.shares[leaf, :, :4]
    end = np.minimum(control.stop[leaf], expiry)
    reference = m.losses(plan/UNIT)
    truth = reference[0]
    at = np.arange(len(end))
    expected = truth[at, j, end]
    direct = np.empty((len(end), len(NAMES)))
    worst = 0.
    before = engine.calls
    for start in range(0, len(end), 256):
        sl = slice(start, start+256)
        rows = at[sl]
        record = replay(engine, control, panel["x"][sl], expiry)
        ordered, last = record["ledger"], record["last"]
        mask = np.arange(4) <= last[:, None]
        balance = 16*UNIT-(plan[sl] @ PRICES).cumsum(1)-(FEES*UNIT).astype(np.int64)
        require(np.array_equal(end[sl], last) and np.array_equal(ordered[mask, :4], plan[sl][mask])
                and np.array_equal(ordered[mask, 4], balance[mask]) and (ordered[~mask] == -1).all()
                and np.isnan(record["q"][~mask]).all(), "charged prefix")
        require(np.array_equal(record["first"], panel["first"][sl]) and
                np.array_equal(record["color"], panel["colors"][rows, last]), "causal grammar")
        targets = {k: panel[k][sl] for k in ("text", "y")}
        direct[sl] = score(record, targets, labels[sl], m.p[sl, expiry], m.scales, cached)
        worst = max(worst, float(abs(direct[sl, :4]-expected[sl]).max()),
                    float(abs(direct[sl, 5]+reference[2][rows, j, last]).max()))
    require(worst < 1.e-8 and engine.calls-before == 4*(end+1).sum(), "independent repricing")
    return direct, np.bincount(end, minlength=4), engine.calls-before, worst


def work(name):
    torch.set_num_threads(1)
    debit = bind(IMAGE)
    labels = associations(DATA)
    q, v = estimates(ROOT, DATA, name, FIT)
    m = Market(DATA, q, v, DESIGN, FIT["stats"]["prior"])
    del q, v
    def executor(j):
        net = None if name in SIMPLE else restore(ROOT, f"{name}_all_{SEEDS[j]}", FIT)
        return Executor(debit, FIT["stats"], DESIGN, net, name)
    engines = [executor(j) for j in range(1 if name in SIMPLE else 3)]
    cache = {}
    results = {}
    arrays = dict(preference=m.p.mean(1), ids=DATA["ids"])
    for key, spec in PLANS[name].items():
        start = time.monotonic()
        table = Control(spec)
        receipts = np.zeros(4, int)
        raw = np.empty((len(engines), 4, len(labels), len(NAMES)))
        calls = gap = 0
        for j, engine in enumerate(engines):
            for expiry in range(4):
                r, count, paid, err = audit(spec, m, DATA, engine, j, expiry, table, labels, cache)
                raw[j, expiry] = r
                gap = max(gap, err)
                receipts += count
                calls += paid
        scores = raw.mean((0, 1))
        scores[:, 7] = logsumexp(raw[..., 7], axis=(0, 1))-np.log(raw.shape[0]*4.)
        point = float(DATA["w"] @ scores[:, 6 if spec["kind"] == "risk" else 5])
        if STAGE == "dev":
            require(abs(point-spec["rounded"]) < 1.e-9, "plan objective")
        arrays[key] = scores
        results[key] = dict(gap=gap, projected=point, calls=calls, deliveries=int(receipts.sum()),
                            receipts=receipts.tolist(), seconds=time.monotonic()-start)
        print("paid", name, key, calls, point, gap, flush=True)
    digest_arrays = identity(arrays)
    np.savez(ROOT/"structured"/f"orders-{STAGE}-{name}.npz", **arrays, fingerprint=digest_arrays)
    return name, dict(controls=results, arrays=digest_arrays)


def run(root, stage, image):
    global ROOT, STAGE, IMAGE, DATA, DESIGN, FIT, PLANS
    torch.set_num_threads(1)
    ROOT, STAGE, IMAGE = root, stage, image
    PLANS = read("filtered-plans.json")
    require(PLANS["sources"] == fit_sources(), "strategy sources")
    PLANS = PLANS["plans"]
    DESIGN, FIT, DATA = design(), parameters(), load(root, stage)
    versions = manifest(stage)
    with ProcessPoolExecutor(5, mp_context=mp.get_context("fork")) as jobs:
        table = dict(jobs.map(work, ALL))
    require(manifest(stage) == versions, "same source")
    return dict(plans=table, sources=versions, stage=stage, n=len(DATA["ids"]), elf=ELF, names=NAMES)


if __name__ == "__main__":
    os.umask(0o077)
    part, path = sys.argv[1:]
    require(part in ("dev", "test"), "panel")
    dump(Path(f"filtered-{part}-live.json"), run(Path(os.environ["GRID_ROOT"]), part, Path(path)))
