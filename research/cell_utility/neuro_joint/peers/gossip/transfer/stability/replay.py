"""Reconstruct component predictions without using any score-selected weight."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import SLOTS
from ..directions.local import fit
from ..directions.reduce import slots
from ..local_gate.train import LAYOUTS, REGIMES, SEEDS
from ..policy import load
from ..projection.study import forecast
from ..robust.experiment import assignments
from ..robust.partitions import DOMAINS, receivers
from ..scarce.ownership import prepare
from ..selector import check
from ..statistics.estimators import tree
from .risks import grid_hits


@dataclass(frozen=True)
class Frozen:
    group: object
    priors: np.ndarray
    price: dict


def freeze(training, mode, seed):
    group = prepare(training, mode, seed)
    p = np.stack([m.prior[SLOTS] for m in group.models])
    counts = np.stack([slots(m) for m in group.models])
    priors, costs = [], []
    for order in assignments(seed):
        clusters, price = tree(order, p, counts, "ward", 0)
        priors.append(np.stack([fit(item, *rows).prior
                                for item,rows in zip(group.local,clusters,strict=True)]))
        costs.append(price)
    check(all(x == costs[0] for x in costs), "tree cost changed")
    return Frozen(group,np.stack(priors, axis=1),costs[0])


def predict(policy, i, inputs):
    base = policy.group.refits[i].predict(inputs)[0]
    peer = forecast(policy.group.models[i], inputs, policy.priors[i])
    return base, peer-base[:,None]


def evaluate_receiver(policy, i, trials):
    curves, hits = [], []
    for t in trials:
        x = t.inputs
        p, d = predict(policy,i,x)
        r = t.y[:,None]-p[:,None]
        rows = np.stack((np.broadcast_to(r**2, d.shape), d**2, d*(2*r-d)), axis=-1)
        values = np.zeros((x.n,LAYOUTS,3))
        np.add.at(values,x.task,rows)
        curves.append(values/np.bincount(x.task)[:,None,None])
        hits.append(grid_hits(p,d,t.y,x.task))
    return np.stack(curves).mean(axis=0).transpose(1,0,2), np.stack(hits).mean(axis=0)


def strata(policy, d, trials):
    ids = receivers(d)
    data = [evaluate_receiver(policy, i, trials) for i in ids]
    curves, hits = [np.stack(items) for items in zip(*data,strict=True)]
    output = dict(equal=(curves.mean(axis=0), hits.mean(axis=0)))
    heavy = policy.group.heavy[ids]
    if heavy.any():
        check(heavy.sum()==1, "heavy count")
        output["small"] = (curves[~heavy].mean(axis=0), hits[~heavy].mean(axis=0))
    return output


def reconstruct(repo):
    training, _ = load(repo, "fit")
    models = {k: [freeze(training,k,s) for s in SEEDS] for k in REGIMES}
    del training
    costs = [p.price for policies in models.values() for p in policies]
    check(all(x == costs[0] for x in costs), "wire audit")
    score, _ = load(repo, "score")
    curves, hits = {}, {}
    for d,name in enumerate(DOMAINS):
        (trials,) = zip(*score[d*4:d*4+4],strict=True)
        for mode, policies in models.items():
            rows = [strata(p,d,trials) for p in policies]
            for group in rows[0]:
                key = f"{mode}.{name}.{group}"
                curves[key], hits[key] = [np.stack(values) for values in
                                          zip(*(r[group] for r in rows),strict=True)]
    return curves, hits, costs[0]
