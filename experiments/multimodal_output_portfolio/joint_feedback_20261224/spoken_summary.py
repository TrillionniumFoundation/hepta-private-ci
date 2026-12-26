"""Pooled CE, paired speaker comparisons, four modal losses and exact reweighting stress."""
from pathlib import Path
import json
import os
import sys

import numpy as np
from scipy.special import logsumexp
from av_data import digest, identity, dump, weights
from bank_eval import sign_p
from bounded_risk import PRIMARY, ce
from fallback_offer import ARMS, BODIES
from rebalance_eval import log_inverse
from resource_opt import require
from spoken_risk import NAMES, envelope
from spoken_run import path, sources
from spoken_source import SPLIT


def retrieve(root, stage, body):
    live = json.loads(Path(f"spoken-{stage}-live.json").read_bytes())
    require(live["sources"] == sources(stage) and live["arms"] == list(ARMS), "replay")
    complete = []
    for i in SPLIT[stage]:
        with np.load(path(root, stage, i, body), allow_pickle=False) as z:
            data = dict(scores=z["scores"], probability=z["probability"])
            require(str(z["source"]) == live["source"] and identity(data) == str(z["arrays"]), "score data")
        n = len(data["probability"])
        require(data["scores"].shape == (len(ARMS), n, len(NAMES)), "panel")
        complete.append((data["scores"], data["probability"], np.full(n, i)))
    a, p, groups = (np.concatenate(x, axis=axis) for x, axis in zip(zip(*complete), (1, 0, 0)))
    require(len(p)*12 == sum(live["models"][body]["served_per_arm"]) and (a[:, :, 4] == a[0, :, 4]).all(),
            "paid")
    return a, p, groups


def metric(scores, p, w):
    mean = float(w @ p)
    x = dict(zip(NAMES, (w @ scores).tolist()))
    x["bounded_ce"] = ce(x["bounded"], mean, PRIMARY)
    x["exp_log"] = float(logsumexp(np.log(w)+scores[:, 7]))
    x["exp_ce"] = log_inverse(x["exp_log"], mean)
    x["min_conditional"] = float(-scores[:, 5].max())
    return x


def group(scores, p, ids):
    out, people = {}, {}
    who = np.unique(ids)
    w = weights(ids)
    compare = ("bounded_ce", "exp_ce", "accuracy", "exact")
    for tag, x in zip(ARMS, scores, strict=True):
        row = metric(x, p, w)
        values = []
        for i in who:
            idx = ids == i
            r = metric(x[idx], p[idx], np.full(idx.sum(), 1./idx.sum()))
            values.append([r[k] for k in compare])
        people[tag] = np.asarray(values)
        out[tag] = dict(scores=row)
        if tag == ARMS[0]:
            continue
        paired = {}
        for j, k in enumerate(compare):
            d = people[tag][:, j]-people["original"][:, j]
            wins, losses = int((d > 1.e-12).sum()), int((d < -1.e-12).sum())
            paired[k] = dict(wins=wins, losses=losses, ties=len(who)-wins-losses,
                average=float(d.mean()), minimum=float(d.min()), maximum=float(d.max()), p=sign_p(wins, losses),
                pooled=row[k]-out["original"]["scores"][k])
        stress = envelope(x, scores[0], ids)
        for k, loss in (("bounded_ce", "bounded"), ("exp_ce", "exp_log")):
            val = paired[k]["pooled"]
            delta = stress["speakers"][loss]["average"]
            require(val*delta <= 0. or abs(val) < 1.e-11, "monotone root")
        out[tag].update(paired=paired, stress=stress)
    return out, people


def summary(root, stage):
    book = {}
    compare = None
    for b in BODIES:
        x, p, ids = retrieve(root, stage, b)
        result, people = group(x, p, ids)
        if compare is None:
            compare = p, ids, people
        else:
            require(np.array_equal(p, compare[0]) and np.array_equal(ids, compare[1]), "common clock")
        book[b] = result
        print(b)
        for tag, r in result.items():
            print(tag, *(round(r["scores"][k], 6) for k in
                ("bounded_ce", "exp_ce", "accuracy", "exact", "text", "image", "energy", "motion")))
    target = book["centered"]["joint"]
    print("primary", target["paired"]["bounded_ce"])
    print("record", {k: (v["stress"], v["radius"]) for k, v in target["stress"]["recordings"].items()})
    return dict(models=book, sources={k: digest(k) for k in
           (f"spoken-{stage}-live.json", "spoken_risk.py", "spoken_summary.py", "bounded_risk.py",
            "rebalance_eval.py", "bank_eval.py")}, stage=stage, actors=len(np.unique(ids)), n=len(ids),
            primary=target["paired"]["bounded_ce"])


if __name__ == "__main__":
    name = sys.argv[1]
    dump(Path(f"spoken-{name}-results.json"), summary(Path(os.environ["GRID_ROOT"]), name))
