"""Replay the entire four-date output, pricing all possible delivery times independently."""
import json
import os
from pathlib import Path

import numpy as np

from av_data import CUTS, digest, dump, weights
from av_opt import ETA
from dates_data import SIG, test_data
from dates_opt import Allocation, choices, FEES, RISKS
from debit import UNIT
from resource_opt import C, aggregate, require

MAIN = "forward_dist_feedback"
PANELS = ("valid", "test", "transfer", "intensity")


def compare(a, b, ids):
    def contrast(ix):
        w = np.repeat(weights(ids[ix])/4., 4)
        return aggregate(a[ix].ravel(), w, ETA)[0]-aggregate(b[ix].ravel(), w, ETA)[0]
    all_ids = np.unique(ids)
    personal = [contrast(ids == i) for i in all_ids]
    drops = [contrast(ids != i) for i in all_ids]
    return dict(delta=contrast(np.ones(len(ids), bool)), delete=[min(drops), max(drops)],
                win=sum(int(x > 1.e-12) for x in personal), loss=sum(int(x < -1.e-12) for x in personal))


def actual(pred, target, amount, scale):
    # This evaluator never constructs a Gram matrix.
    rows = []
    output = pred[:, 4].copy()
    for t in range(4):
        losses = []
        for m, (a, b) in enumerate(zip(CUTS, CUTS[1:])):
            output[:, a:b] += amount[:, t, m, None]*(pred[:, t, a:b]-pred[:, 4, a:b])
            losses.append(((output[:, a:b]-target[:, a:b])**2).sum(1)/(2. if m == 0 else b-a))
        require(abs(output[:, :27].sum(1)-1.).max() < 1.e-10 and output.min() >= -1.e-11
                and output.max() <= 1.+1.e-11, "four vectors")
        rows.append(np.stack(losses, 1))
    loss = np.stack(rows, 1)
    q = 1.-loss/scale
    spent = np.cumsum(amount @ C, 1)
    y = q.sum(2)/8. + q.min(2)/2. - (FEES+spent/16.)/256.
    return y, loss, spent


def measure(p, x, proposals, target, scale):
    a = p.increments(x)
    require(x.min() >= 0. and (x <= p.upper).all() and (p.A @ x-p.B).max() < 1.e-11
            and a.sum(1).max() <= 1.+1.e-11, "action")
    y, loss, cost = actual(proposals, target, a, scale)
    v, _, _, _, _, ref, use = p.value(x)
    err = float(abs(y-ref).max())
    require(err < 1.e-10 and abs(cost-use).max() < 1.e-10, "independent")
    w = p.w
    vals = {k: p.events.value(y, k)[0] for k in RISKS}
    require(abs(v-vals[p.risk]) < 1.e-11, "score")
    stages = [aggregate(z, w, ETA)[0] for z in y.T]
    units = np.floor(a*UNIT).astype(np.int64)
    grid = actual(proposals, target, units/UNIT, scale)[0]
    grid_delta = float(abs(grid-y).max())
    left = (16*UNIT-np.cumsum(units @ C.astype(int), 1)-(FEES*UNIT).astype(int))
    require(left.min() >= 0 and units.sum(1).max() <= UNIT, "integer")
    trace = np.concatenate((units, left[:, :, None]), 2).astype("<u4")
    return dict(values=vals, stages=stages, resources=(w @ cost).tolist(),
                peak=float((FEES+cost).max()), direct=err, rounding=grid_delta,
                loss=(w @ loss.mean(1)).tolist(),
                worst=float(w @ (1.-loss/scale).min(2).mean(1))), y, trace


def panel(root, name, lock, frozen, info):
    label, data, report, pred, goal = test_data(root, name, info, lock)
    scale = np.array(json.loads(Path("av-training.json").read_bytes())["scale"])
    table, net, traces = {}, {}, []
    for key, spec in choices():
        if spec[0] != label:
            continue
        handle = key.split("_", 1)[1]
        path = root/"dates"/(key+".npy")
        require(digest(path) == frozen["policies"][key]["table"], "frozen")
        x = np.load(path, allow_pickle=False)
        p = Allocation(data, *spec)
        record, y, trace = measure(p, x, pred, goal, scale)
        table[handle] = record
        net[handle] = y
        traces.append(trace)
    contrasts = {key: compare(net[MAIN], y, data["ids"]) for key, y in net.items() if key != MAIN}
    for key, c in contrasts.items():
        c["final"] = table[MAIN]["values"]["final"] - table[key]["values"]["final"]
    return dict(policies=table, primary=MAIN, comparisons=contrasts, calibration=label,
                n=len(data["ids"]), actors=len(np.unique(data["ids"])), check=report,
                common=[len(t.mass) for t in p.events.end],
                counts={k: np.bincount(data[k][:, -1], minlength=16).tolist() for k in SIG}), \
        np.concatenate(traces)


def evaluate(root):
    lock = json.loads(Path("dates-data.json").read_bytes())
    frozen = json.loads(Path("dates-freeze.json").read_bytes())
    info = json.loads(Path("novel-panel.json").read_bytes())
    require(digest("dates-data.json") == frozen["inputs"] and
            all(digest(k) == v for k, v in frozen["source"].items()), "sources")
    panels, traces = {}, []
    for name in PANELS:
        panels[name], trace = panel(root, name, lock, frozen, info)
        print(name, panels[name]["policies"][MAIN]["values"], flush=True)
        traces.append(trace)
    path = root/"dates"/"private.dat"
    log = np.concatenate(traces)
    log.tofile(path)
    return dict(freeze=digest("dates-freeze.json"), code=digest(__file__),
                inputs=digest("novel-panel.json"), panels=panels, plans=len(log), trace=digest(path))


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("dates-results.json"), evaluate(Path(os.environ["AV_CACHE"])))
