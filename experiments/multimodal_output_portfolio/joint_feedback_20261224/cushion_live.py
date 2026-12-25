"""Execute only the precommitted rho=1/4 policy, rerouting on partial histories."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
from av_data import dump, digest, identity, weights
from cushion import profile
from cushion_fit import sources as training
from debit import UNIT
from exchange import LOT, PRICES
from exchange_book import stream
from exchange_fit import saved, SEEDS, restore
from exchange_live import collapse
from exchange_eval import pair
from filtered_data import history, load
from filtered_eval import summaries
from filtered_live import NAMES, associations, score
from filtered_market import Market
from native_circulate import bind as move, ELF as RECEIVER
from native_debit import bind as pay, ELF as BANK
from resource_opt import require
from switching import receive
from switching_eval import average, table
from switching_fit import BODIES
from switching_live import Routed
from switching_market import paths
from verify_ewt import read


def sources(stage):
    return {k: digest(k) for k in ("cushion_live.py", "cushion.py", "cushion-plans.json", "switching_live.py",
            "switching_eval.py", "switching_market.py", "exchange_book.py", "exchange_live.py",
            "exchange_eval.py", "filtered_live.py", "filtered_eval.py", "circulate-build.json",
            "debit-build.json", f"spoken-{stage}-panel.json", f"switching-{stage}-live.json",
            f"exchange-{stage}-live.json")}


@torch.inference_mode()
def execute(job):
    body, seed = job
    torch.set_num_threads(1)
    start = time.monotonic()
    name = f"{body}_exchange_risk_{seed}"
    model = restore(ROOT, name, FIT)
    flow = np.array(PLANS[body]["q24"], dtype=np.int64)
    n = len(PANEL["x"])
    x, colors, design = PANEL["x"], PANEL["colors"], FIT["design"]
    orders, q, v, base = paths(model, x, colors)
    m = Market(PANEL, q[:, None], v[:, None], design, FIT["stats"]["prior"])
    lots, bound = receive(flow/UNIT, orders, base, history(x, design["cuts"])[:, :3])
    amount = lots*LOT/PRICES
    truth, fee, reward, _ = m.losses(amount)
    raw = np.empty((4, n, len(NAMES)))
    calls = moves = changes = 0
    actual = np.zeros(4)
    handlers = pay(DEBIT), move(CIRCULATE)
    for i in range(0, n, 256):
        sl = slice(i, i+256)
        account = Routed(model, len(x[sl]), *handlers, flow, design["cuts"])
        for t, ship in enumerate(stream(account, lambda a, b: x[sl, a:b])):
            require((ship["ledger"][:, t+1:] == -1).all() and np.isnan(ship["q"][:, t+1:]).all() and
                    np.array_equal(ship["ledger"][:, :t+1, :4], amount[sl, :t+1]*UNIT), "paid path")
            require(np.array_equal(ship["color"], colors[sl, t]) and
                    np.array_equal(ship["first"], PANEL["first"][sl]), "filtration")
            targets = {k: PANEL[k][sl] for k in ("text", "y")}
            raw[t, sl] = score(ship, targets, LABELS[sl], m.p[sl, t], m.scales)
        calls += account.calls
        moves += account.moves
        changes += account.nonzero
        actual = np.maximum(actual, account.error)
    z = raw.transpose(1, 0, 2)
    err = max(float(abs(z[:, :, :4]-truth[:, 0]).max()), float(abs(z[:, :, 4]-fee).max()),
              float(abs(z[:, :, 5]+reward[:, 0]).max()))
    require(err < 1.e-8 and np.array_equal(actual, bound) and calls == n*16 and moves == n*84,
            "separate pricing")
    a = dict(ids=PANEL["ids"], preference=m.p.mean(1), held=collapse(raw))
    np.savez(ROOT/"exchanges"/f"cushion-{STAGE}-{name}.npz", **a)
    print(name, err, calls, moves, flush=True)
    return name, dict(calls=calls, moves=moves, changes=int(changes), error=err, bound=bound, arrays=identity(a),
                      seconds=time.monotonic()-start)


def load_rows(root, stage, logs, ids, p):
    data = {}
    for body in BODIES:
        rows = []
        for seed in SEEDS:
            name = f"{body}_exchange_risk_{seed}"
            with np.load(root/"exchanges"/f"cushion-{stage}-{name}.npz", allow_pickle=False) as z:
                a = dict(z)
            require(identity(a) == logs[name]["arrays"] and np.array_equal(ids, a["ids"]) and
                    np.array_equal(p, a["preference"]), "matching rows")
            rows.append(a["held"])
        data[body+"_cushion"] = average(rows)
    return data


def run(root, stage, bank, circuit):
    global ROOT, STAGE, PANEL, FIT, LABELS, DEBIT, CIRCULATE, PLANS
    torch.set_num_threads(1)
    ROOT, STAGE, DEBIT, CIRCULATE = root, stage, bank, circuit
    FIT, PANEL = saved(), load(root, stage)
    LABELS = associations(PANEL)
    pinned = sources(stage)
    plans = read("cushion-plans.json")
    require(plans["sources"] == training(), "frozen controls")
    PLANS = plans["schedules"]
    with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as pool:
        logs = dict(pool.map(execute, [(b, s) for s in SEEDS for b in BODIES]))
    data, ids, p = table(root, stage)
    data.update(load_rows(root, stage, logs, ids, p))
    scores, people, risk, pairs = {}, {}, {}, []
    for k, x in data.items():
        scores[k], people[k] = summaries(x, ids, p)
    groups = [np.flatnonzero(ids == i) for i in np.unique(ids)]
    j = [6, 0, 1, 2, 3]
    for body in BODIES:
        label = body+"_cushion"
        ref = body+"_disabled"
        diff = data[label][:, j]-data[ref][:, j]
        require(np.max(abs(data[label][:, 4]-data[ref][:, 4])) < 1.e-12, "fixed charge")
        r = profile(diff, weights(ids), groups, .25)
        risk[body] = r
        if stage == "dev":
            plan = PLANS[body]
            target = (plan["second"] or plan["first"]["0.25"])["deployed"]
            require(all(np.max(abs(np.array(r[k])-target[k])) < 1.e-9 for k in r), "design")
        for other in ("disabled", "protected", "enabled"):
            pairs.append(pair(label, body+"_"+other, scores, people))
        print(body, scores[label]["ce"], r["robust"], flush=True)
    require(sources(stage) == pinned, "same sources")
    return dict(n=len(ids), stage=stage, sources=pinned, models=logs, debit=BANK, receiver=RECEIVER,
                comparisons=pairs, risk=risk, scores=scores, people=len(groups))


if __name__ == "__main__":
    os.umask(0o077)
    stage, debit, circuit = sys.argv[1:]
    require(stage in ("dev", "test"), "panel")
    dump(Path(f"cushion-{stage}-live.json"), run(Path(os.environ["GRID_ROOT"]), stage, Path(debit), Path(circuit)))
