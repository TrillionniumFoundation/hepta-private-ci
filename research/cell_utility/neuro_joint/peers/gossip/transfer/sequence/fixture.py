"""Trusted fixture for input-only predictions and completion-only event receipts."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import D, N
from ..directions.local import fit
from ..local_gate.train import LAYOUTS, REGIMES, SEEDS, build
from ..policy import Inputs, load
from ..projection.study import forecast
from ..robust.partitions import receivers
from ..scarce.ownership import prepare
from ..selector import check
from .events import DOMAINS
from .online import release_terms


DEPLOYMENTS = len(SEEDS)*LAYOUTS


@dataclass(frozen=True)
class Bank:
    group: object
    priors: np.ndarray
    price: dict


def freeze(training, mode, seed):
    group = prepare(training,mode,seed)
    sources, prices = build(group.models,seed)
    bank = np.stack([[[fit(item,*candidate).prior for candidate in row] for row in sources[i]]
                     for i,item in enumerate(group.local)])
    return Bank(group, bank, prices)


def provision(repo):
    training, _ = load(repo,"fit")
    fixed = {k:[freeze(training,k,s) for s in SEEDS] for k in REGIMES}
    bills = [x.price[rule] for banks in fixed.values() for x in banks for rule in ("ward","random")]
    check(all(b == bills[0] for b in bills), "wire cost")
    return fixed, bills[0]


def input_only(banks, panels):
    sizes = [len(p.raw) for p in panels]
    inputs = Inputs(tuple(r for p in panels for r in p.raw), np.concatenate([p.bins for p in panels]),
                    np.repeat(np.arange(len(panels)), sizes),len(panels))
    base = np.empty((len(inputs.raw),len(SEEDS),LAYOUTS,N))
    difference = np.empty((*base.shape,2))
    for j, frozen in enumerate(banks):
        for i, model in enumerate(frozen.group.models):
            p = frozen.group.refits[i].predict(inputs)[0]
            base[:,j,:,i] = p[:,None]
            q = forecast(model,inputs,frozen.priors[i].reshape(-1,D))
            difference[:,j,:,i] = q.reshape(len(p),LAYOUTS,2)-p[:,None,None]
    bounds = np.cumsum([0,*sizes])
    p = base.reshape(len(inputs.raw),-1)
    d = difference.reshape(len(inputs.raw),-1,2)
    return [(p[start:end],d[start:end]) for start,end in zip(bounds[:-1],bounds[1:],strict=True)]


def home_indexes(d):
    return np.arange(DEPLOYMENTS*N).reshape(DEPLOYMENTS,N)[:,receivers(d)].ravel()


@dataclass(frozen=True)
class Fixture:
    events: tuple
    candidates: tuple

    def disclose(self, i):
        # Only granted by the trusted release scheduler. Never reads evaluator y.
        return release_terms(*self.candidates[i],self.events[i].observed)

    def home(self, domain):
        keep = [i for i,e in enumerate(self.events) if e.domain == domain]
        cols = home_indexes(DOMAINS.index(domain))
        return Fixture(tuple(self.events[i] for i in keep),
                       tuple((self.candidates[i][0][:,cols],self.candidates[i][1][:,cols,:])
                             for i in keep))
