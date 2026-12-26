"""Evaluate common plausible response triples on actual live paths. No labels sent to the model."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import time

import numpy as np
from audience_data import read
from audience_transport import Coupling
from audience_utility import SPANS, classify
from av_data import digest, dump, weights
from av_opt import ETA
from dates_opt import FEES
from debit import PRICES, UNIT
from resource_opt import require

LABELS = ("local_forward", "leak_forward", "roll_forward", "local_fixed",
          "lookup_forward_feedback", "ridge_forward_feedback", "lookup_forward_single")
PAIRS = ((0, 1), (0, 2), (0, 3), (4, 5), (4, 6))


def moment(out, paid, target, scale):
    """The same three votes appear at every delivery date in a given clip."""
    losses, metrics = classify(out, target, scale)
    expense = (FEES+(paid[:, :, :4] @ PRICES).cumsum(1)/(UNIT*16.))/256.
    n = len(out)
    value = np.zeros((n, 6, 6, 6))
    for t in range(4):
        text = losses[:, t, 0, None, None, None]
        parts = []
        for m, (l, r) in enumerate(SPANS[1:]):
            prob = out[:, t, r-6:r]
            individual = .5*(1.+(prob**2).sum(1, keepdims=True))-prob
            term = .5*(metrics["physical"][:, t, m, None]/scale[m]+individual)
            shape = [n, 1, 1, 1]
            shape[m+1] = 6
            parts.append(term.reshape(shape))
        total = text+parts[0]+parts[1]+parts[2]
        worst = np.maximum(np.maximum(text, parts[0]), np.maximum(parts[1], parts[2]))
        y = 1.-total/8.-worst/2.-expense[:, t, None, None, None]
        value += np.exp(-ETA*y)/4.
    return value


def matrices(root, stage):
    from audience_bank import load
    from joint_dates import SEEDS
    panel = load(root, stage)
    old = json.loads(Path("audience-live.json").read_bytes())
    require(all(digest(k) == v for k, v in old["sources"].items()), "execution")
    records = old["panels"][stage]["models"]
    inputs = read(root, stage)
    require(np.array_equal(inputs["ids"], panel["ids"]), "rows")
    w = weights(panel["ids"])
    master = Coupling(inputs["votes"], w)
    moments, controls = [], {}
    for j, name in enumerate(LABELS):
        keys = [f"{name}_{seed}" for seed in SEEDS] if j < 4 else [name]
        batch = []
        base = []
        for key in keys:
            path = root/"audience"/(stage+"-live-"+key+".npz")
            require(digest(path) == records[key]["trace"], "ledger")
            with np.load(path, allow_pickle=False) as f:
                values = moment(f["out"], f["receipts"], panel["y"], panel["scale"])
            batch.append(master.select(values))
            base.append(records[key]["ce"])
        moments.append(np.mean(batch, 0))
        controls[name] = dict(mean=float(np.mean(base)), pooled=float(-np.log(
            np.exp(-ETA*np.asarray(base)).mean())/ETA),
            independent=float(-np.log(master.expected(moments[-1]))/ETA))
    return inputs["votes"], w, moments, controls


def solve(job):
    votes, w, moments, i, j = job
    start = time.perf_counter()
    model = Coupling(votes, w)
    a = moments[i]
    if j is None:
        top = model.maximize(a)[0]
        low = model.maximize(-a)[0]
        z = dict(upper=float(-np.log(-low["upper"])/ETA),
                 lower=float(-np.log(top["upper"])/ETA), positive=top, negative=low)
    else:
        z = model.contrast(a, moments[j])
    return i, j, z, time.perf_counter()-start


def run(root):
    votes, w, moments, records = matrices(root, "outer")
    keys = [(j, None) for j in range(len(LABELS))]+list(PAIRS)
    jobs = [(votes, w, moments, i, j) for i, j in keys]
    comparisons, seconds = {}, {}
    with ProcessPoolExecutor(max_workers=5) as workers:
        for i, j, r, duration in workers.map(solve, jobs):
            if j is None:
                key = LABELS[i]
                individual = records[key]
                individual.update(r)
                require(r["lower"]-1.e-10 <= individual["independent"] <= r["upper"]+1.e-10
                        and r["upper"] <= individual["pooled"]+1.e-10, "Jensen")
            else:
                key = LABELS[i]+"__"+LABELS[j]
                left, right = (records[LABELS[k]] for k in (i, j))
                r["unlinked"] = [left["lower"]-right["upper"], left["upper"]-right["lower"]]
                require(r["unlinked"][0]-1.e-10 <= r["lower"] <= r["upper"]+1.e-10
                        and r["upper"] <= r["unlinked"][1]+1.e-10, "common law")
                comparisons[key] = r
            print(key, "%.8f" % r["lower"], "%.8f" % r["upper"], round(duration, 2), flush=True)
            seconds[key] = duration
    return dict(rows=len(w), cells=len(moments[0]), models=records, pairs=comparisons, seconds=seconds,
                sources={k: digest(k) for k in ("audience-live.json", "audience-outer.json",
                    "audience-outer-bank.json", "audience_transport.py", "audience_coupling.py",
                    "AUDIENCE_COUPLING.md", "audience_utility.py", "test_audience_transport.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("audience-coupling.json"), run(Path(os.environ["AV_CACHE"])))
