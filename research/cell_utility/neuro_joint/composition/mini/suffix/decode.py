"""Freeze all models without access to test inputs, let alone future states."""
from dataclasses import dataclass

import numpy as np

from prefix import Q
from ..horizon.predict import Output,forecast,train
from ..learn import COLUMNS, estimate
from ..source import END, INDEX, WORDS, check
from .machine import POLICIES, fit


@dataclass(frozen=True)
class Material:
    inputs: tuple
    paths: np.ndarray

    @property
    def k(self):
        return 5

    @property
    def pairs(self):
        return np.array([8*x[2][0]+x[2][1] for x in self.inputs])


def freeze(source,native):
    raw = Material(source.inputs,source.paths)
    models = {k:fit(raw,k,native) for k in POLICIES}
    check(len({state[2]["training_rows"] for state in models.values()})==1,"source drift")
    direct = estimate(raw.pairs,raw.paths,len(raw.inputs),COLUMNS,len(WORDS),native)
    return models,train(raw),direct


def exact(q):
    # One prefix, eight possible first actions, and 64 possible pairs.
    check(q.shape[1:]==(73,9) and (q.sum(axis=2)==Q).all(),"invalid branch law")
    a,b,c = WORDS.T
    mass = q[:,0,a].astype(object)
    second = np.where(a==END,Q,q[:,1+np.minimum(a,7),b])
    third = np.where(b==END,Q,q[:,9+8*np.minimum(a,7)+np.minimum(b,7),c])
    mass *= second.astype(object)
    mass *= third.astype(object)
    check((mass.sum(axis=1)==Q**3).all(),"path coverage")
    return Output(mass.astype(float)/float(Q**3),mass.argmax(axis=1))


def issue(frozen,inputs):
    models,tables,direct = frozen
    index = np.array([8*x[2][0]+x[2][1] for x in inputs])
    pair = direct[index]
    copy = np.array([INDEX[x[1]*3] for x in inputs])
    report = dict(direct=Output(pair/Q,pair.argmax(1)),rich=forecast(tables,inputs,4,16),
                  copy=Output(np.eye(len(WORDS))[copy],copy))
    keys = sorted({x[-1] for x in inputs})
    lookup = {k:i for i,k in enumerate(keys)}
    expand = np.array([lookup[x[-1]] for x in inputs])
    for name,(machine,probabilities,_) in models.items():
        routes = np.stack([machine.route(observed) for observed in keys])
        out = exact(probabilities[routes])
        report[name] = Output(out.p[expand],out.best[expand])
    return report
