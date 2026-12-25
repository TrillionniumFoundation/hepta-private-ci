"""Measure the price and sensitivity of learning dated offers from paid snapshots."""
from pathlib import Path
import os
import sys
import time

import numpy as np
import torch
from scipy.special import logsumexp
from av_data import dump, digest
from bounded_risk import curve, PRIMARY, ce
from debit import PRICES, UNIT, reserve
from exchange_fit import SEEDS, restore, saved
from filtered_data import (DATES, PHYS, FLOOR, load, opening, condition, uniform, spelling,
                           at_target)
from filtered_market import Market
from native_debit import bind, ELF
from rebalance_eval import log_inverse
from rebalance_price import RISK
from resource_opt import require
from syntax_law import laws, grammar, factors
from verify_ewt import read
from vintage import plans

BITS = (None, 8, 16, 24)


def material():
    return {k: digest(k) for k in ("vintage_eval.py", "vintage.py", "vintage-plans.json", "VINTAGE.md",
              "exchange-fits.json", "exchange_fit.py", "filtered_data.py", "filtered_market.py",
              "native_debit.py", "debit-build.json", "syntax_law.py", "spoken-dev-panel.json")}


@torch.inference_mode()
def offers(model, x, width=256):
    q, v = [], []
    for start in range(0, len(x), width):
        z = x[start:start+width]
        text, physical = [], []
        for i, cut in enumerate(DATES):
            current = z[:, :cut]
            _, allowed = grammar().visible(current[..., :27].argmax(2))
            _, logit, proposal, _ = model(torch.from_numpy(current), "exchange", True)
            text.append(factors(logit[:, -1].numpy(), allowed))
            physical.append(proposal[:, -1].numpy())
        q.append(np.stack(text, 1))
        v.append(np.stack(physical, 1))
    return np.vstack(q), np.vstack(v)


class Counter:
    def __init__(self, image):
        self.fn = bind(image)
        self.calls = 0

    def __call__(self, *args):
        self.calls += 1
        return self.fn(*args)


def pay(debit, orders, n):
    history = []
    for policy in orders:
        held = [0]*4
        cash, ledger = 15*UNIT, []
        for order in policy:
            compare = (tuple(a+b for a, b in zip(held, order)), cash-sum(c*b for c, b in zip(PRICES, order)))
            for _ in range(n):
                result = reserve(debit, held, order, cash)
                require(result == compare, "receipt")
            held, cash = result
            ledger.append(order)
        history.append(ledger)
    return np.array(history)/UNIT


def operator(order, j):
    """j is number of dates. Shape [4 policies, j dates, 4 heads]."""
    part = order[:, :j].copy()
    part[..., 0] *= 1.-FLOOR
    matrices = part.transpose(2, 0, 1)
    ranks = np.linalg.matrix_rank(matrices).tolist()
    answer = np.linalg.pinv(matrices, rcond=1.e-12)
    norms = abs(answer).sum(2).max(1)
    singular = np.linalg.svd(matrices, compute_uv=False)[:, -1]
    require(abs(matrices @ answer @ matrices-matrices).max() < 1.e-10, "inverse")
    return matrices, answer, dict(ranks=ranks, norms=norms.tolist(), singular=singular.tolist())


def diagnostic(initial, actual, matrix, inverse, full, label, values, expected=None):
    """Columnwise reconstruction for scalar likelihood, physical coordinates and entire text laws."""
    offset = actual-initial[:, None]
    y = initial[:, None]+matrix @ offset
    if expected is not None:
        require(abs(y-expected).max() < 1.e-10, "delivered content")
    norm = np.linalg.norm(inverse, np.inf)
    require(y.min() >= -1.e-10 and y.max() <= 1.+1.e-10, "range")
    for bits in BITS:
        delta = 0. if bits is None else .5/2**bits
        observed = y if bits is None else np.rint(y*(2**bits))/(2**bits)
        inferred = initial[:, None]+inverse @ (observed-initial[:, None])
        discrepancy = abs(inferred-actual)
        if full:
            require(discrepancy.max() <= norm*delta+1.e-10, "numerical enclosure")
        key = "exact" if bits is None else f"q{bits}"
        stats = values.setdefault(label, {}).setdefault(key, [0., 0., 0, 0, 0.])
        stats[0] = max(stats[0], float(discrepancy.max()))
        stats[1] += float((discrepancy**2).sum())
        stats[2] += discrepancy.size
        stats[3] += int(((inferred < -1.e-10) | (inferred > 1.+1.e-10)).sum())
        stats[4] = max(stats[4], float(norm*delta))
    return y


def price(m, orders):
    out = []
    for policy in orders:
        a = np.broadcast_to(policy, (len(m.p), 4, 4))
        loss, fee, y, _ = m.losses(a)
        y = y[:, 0]
        bounded = curve(y, m.p, PRIMARY)[0]
        p = m.p
        a, b = RISK
        log = np.logaddexp(np.log((1.-p)/a)-a*y, np.log(p/b)-b*y)
        out.append(np.concatenate((np.stack((y, bounded, log, fee), 2), loss[:, 0]), 2))
    return np.stack(out, 1)


def audit(data, q, v, m, initial, order, score, sub, values):
    audit = []
    for j in range(1, 5):
        matrix, inverse, meta = operator(order, j)
        audit.append(meta)
        t = j-1
        colors = data["colors"][:, t]
        posterior = condition(q[:, :j], colors[:, None])
        mass = at_target(posterior, data["target"][:, None])
        p0 = at_target(uniform(colors), data["target"])
        p = diagnostic(p0[:, None], mass[..., None], matrix[0], inverse[0], meta["ranks"][0] == j,
                       "target_mass", values)
        require(abs(-np.log(p[..., 0])/m.scales[0]-score[:, :, t, 4]).max() < 1.e-10, "target")
        for h, (a, b) in enumerate(PHYS, 1):
            y = diagnostic(initial[:, a:b], v[:, :j, a:b], matrix[h], inverse[h], meta["ranks"][h] == j,
                           ("text", "image", "energy", "motion")[h], values)
            mse = ((y-data["y"][:, None, a:b])**2).mean(2)/m.scales[h]
            require(abs(mse-score[:, :, t, h+4]).max() < 1.e-9, "physical")
        for k in range(4):
            idx = sub[data["first"][sub] == k]
            if not len(idx):
                continue
            p0 = laws(k, uniform(colors[idx]))
            actual = np.stack([laws(k, posterior[idx, u]) for u in range(j)], 1)
            expected = np.stack([spelling(k, np.broadcast_to(plan[:j, 0], (len(idx), j)),
                                         q[idx, :j], colors[idx]) for plan in order], 1)
            diagnostic(p0, actual, matrix[0], inverse[0], meta["ranks"][0] == j,
                       "joint_law", values, expected)
    return audit

def summarize(rows, weights, preference):
    scores = np.stack(rows, 1)
    mean = weights @ scores.mean((1, 2, 3))
    value, bounded, _, cost, text, image, energy, motion = mean
    log = logsumexp(np.log(weights)[:, None, None, None]+scores[..., 2])-np.log(np.prod(scores.shape[1:4]))
    return dict(reward=value, bounded=bounded, exp_log=log, cost=cost, ce=ce(bounded, preference, PRIMARY),
              exp_ce=log_inverse(log, preference), text=text, image=image, energy=energy, motion=motion)


def run(root, image):
    start = time.monotonic()
    torch.set_num_threads(1)
    design = plans()
    require(design["orders"] == read("vintage-plans.json")["orders"], "integer design")
    fit = saved()
    d = load(root, "dev")
    n = len(d["x"])
    sub = np.concatenate([np.flatnonzero(d["ids"] == i)[:8] for i in np.unique(d["ids"])])
    require(len(sub) == 32, "full law panel")
    initial = opening(d["x"], fit["stats"]["prior"])
    debit = Counter(image)
    cases = {k: dict(raw=[], reconstruction={}) for k in design["orders"]}
    identities = []
    for seed in SEEDS:
        name = "centered_exchange_risk_"+str(seed)
        model = restore(root, name, fit)
        identities.append(fit["fits"][name]["final"])
        q, v = offers(model, d["x"])
        market = Market(d, q[:, None], v[:, None], fit["design"], fit["stats"]["prior"])
        for key, ledger in design["orders"].items():
            wallet = pay(debit, ledger, n)
            raw = price(market, wallet)
            r = cases[key]
            r["raw"].append(raw)
            audit_row = audit(d, q, v, market, initial, wallet, raw, sub, r["reconstruction"])
            require(r.setdefault("operators", audit_row) == audit_row, "measurement design")
            print(name, key, debit.calls, round(time.monotonic()-start, 3), flush=True)
    for item in cases.values():
        item["metrics"] = summarize(item.pop("raw"), d["w"], market.mean)
        for label in item["reconstruction"].values():
            for k, (worst, sq, size, invalid, bound) in label.items():
                label[k] = dict(maximum=worst, rmse=(sq/size)**.5, size=size, outside=invalid,
                                noise_bound=bound)
    count = n*len(SEEDS)*len(cases)*4*4
    require(debit.calls == 4*count, "calls")
    return dict(n=n, full_law=len(sub), stage="dev", snapshots=count, debit=debit.calls, elf=ELF,
                reports=cases, sources=material(), parameters=identities, preference=market.mean,
                seconds=time.monotonic()-start)


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("vintage-dev.json"), run(Path(os.environ["GRID_ROOT"]), Path(sys.argv[1])))
