"""Score new recordings with actor-balanced global and support-specific measures."""
from hashlib import sha256
import json
import math
import os
from pathlib import Path

import numpy as np
from av_data import digest, dump, weights
from av_opt import ETA
from bank_data import raw, read, select
from bank_opt import deliver
from bank_policy import BASE, CONTRASTS, index, policies
from dates_eval import compare
from dates_opt import Process, FEES
from debit import UNIT
from resource_opt import aggregate, require


def summarize(ids, score, loss, cost, scale, law=None):
    w = weights(ids)
    q = 1.-loss/scale
    net = q.sum(2)/8.+q.min(2)/2.-(FEES+cost/16.)/256.
    require(abs(net-score).max() < 1.e-11, "direct")
    ce = aggregate(net.ravel(), np.repeat(w/4, 4), ETA)[0]
    stages = [aggregate(a, w, ETA)[0] for a in net.T]
    row = dict(ce=ce, stages=stages, use=(w @ cost).tolist(), losses=(w @ loss.mean(1)).tolist(),
               worst=w @ q.min(2).mean(1), mean=w @ score.mean(1), peak=(cost+FEES).max())
    if law is not None:
        row["forward"] = law.value(net, "forward")[0]
    return row


def sign_p(wins, losses):
    n = wins+losses
    return min(1., 2*sum(math.comb(n, k) for k in range(min(wins, losses)+1))/(2**n))


def adjust(rows):
    ordered = sorted(CONTRASTS, key=lambda k: rows[k]["p"])
    highest = 0.
    for i, key in enumerate(ordered):
        highest = max(highest, min(1., (len(ordered)-i)*rows[key]["p"]))
        rows[key]["holm"] = highest


def compare_all(records, ids, adjust_main=False):
    base, loss, _ = records[BASE]
    rows = {}
    for k, (z, other, _) in records.items():
        if k == BASE:
            continue
        row = compare(base, z, ids)
        row["p"] = sign_p(row["win"], row["loss"])
        heads = []
        for actor in np.unique(ids):
            ix = ids == actor
            delta = loss[ix].mean((0, 1))-other[ix].mean((0, 1))
            personal = compare_single(base[ix])-compare_single(z[ix])
            heads.append(np.r_[delta <= 1.e-12, (delta <= 1.e-12).all() and personal > 1.e-12])
        row["nonworse_and_joint"] = np.sum(heads, 0).tolist()
        rows[k] = row
    if adjust_main:
        adjust(rows)
    return rows


def compare_single(z):
    return aggregate(z.ravel(), np.full(z.size, 1./z.size), ETA)[0]


def actions(d, subset, frozen, root):
    plans = policies(root, subset, frozen)
    for name, (mode, group, table) in plans.items():
        a = table[index(d["dist"], mode)]
        yield name, group, a
    for j, name in enumerate(("L", "H")):
        yield "original_"+name, name, d["shadow"][:, :, j, :, None]


def panel(root, subset, frozen, d):
    scale = d["scale"]
    records, detail = {}, {}
    law = Process(d)
    counts = json.loads(Path("bank-cal-data.json").read_bytes())["sets"][subset]["per_node"]
    empty = np.asarray(counts)[d["dist"][:, -1]] == 0
    for tag, group, a in actions(d, subset, frozen, root):
        offers = select(d, group)
        y, loss, cost, _ = deliver(d["prior"], d["y"], offers, a, scale)
        row = summarize(d["ids"], y, loss, cost, scale, law)
        q24 = np.floor(a*UNIT).astype(np.int64)
        qy, _, _, _ = deliver(d["prior"], d["y"], offers, q24/UNIT, scale)
        row["rounding"] = float(abs(qy-y).max())
        row["units"] = (d["w"] @ a.sum(1).reshape(len(a), -1)).reshape(4, -1).tolist()
        row["offers"] = group
        row["integer"] = sha256(np.asarray(q24, dtype="<u4").tobytes()).hexdigest()
        detail[tag] = row
        records[tag] = y, loss, cost
    for tag in ("empty_stop", "empty_shared"):
        require(np.array_equal(records[tag][0][~empty], records[BASE][0][~empty]), "completion")
    return dict(models=detail, contrasts=compare_all(records, d["ids"]), rows=len(d["ids"]),
                actors=len(np.unique(d["ids"])), empty=int(empty.sum())), records


def run(root):
    frozen = json.loads(Path("bank-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in frozen["sources"].items()), "frozen")
    rawdata = raw(root, "outer")
    out, data = {}, {}
    n = len(rawdata["ids"])
    visited = np.zeros(n, bool)
    for subset in ("ordinary", "script"):
        d = read(root, "outer", subset)
        ix = d["ix"]
        require(np.array_equal(rawdata["ids"][ix], d["ids"]) and not visited[ix].any(), "join order")
        visited[ix] = True
        out[subset], pack = panel(root, subset, frozen, d)
        for key, values in pack.items():
            if key not in data:
                data[key] = tuple(np.full((n, *v.shape[1:]), np.nan) for v in values)
            for dest, val in zip(data[key], values, strict=True):
                dest[ix] = val
    require(visited.all() and all(np.isfinite(z).all() for r in data.values() for z in r), "coverage")
    ids = rawdata["ids"]
    out["all"] = dict(rows=n, actors=len(np.unique(ids)),
                      contrasts=compare_all(data, ids, True),
                      models={k: summarize(ids, *r, d["scale"]) for k, r in data.items()})
    return dict(groups=out, sources={k: digest(k) for k in (
        "bank-freeze.json", "bank-outer-data.json", "bank_eval.py", "bank_policy.py", "BANK_MISSING.md",
        "dates_eval.py", "dates-freeze.json")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("bank-results.json"), result)
    r = result["groups"]["all"]
    print(r["models"][BASE])
    for key in CONTRASTS:
        print(key, r["contrasts"][key])
