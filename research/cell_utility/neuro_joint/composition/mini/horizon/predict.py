"""Task-level selection is separate from the inference interface."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from ..learn import COLUMNS, estimate, hierarchy, smooth, transitions
from ..numeric import decode, recurrent
from ..source import INDEX, WORDS, check
from ..study import collapse
from .cuts import levels


ALPHA = (1,4,16,64)
CLASSES = len(WORDS)


@dataclass(frozen=True)
class Output:
    p: np.ndarray
    best: np.ndarray


def train(data):
    tables = [defaultdict(lambda:np.zeros(CLASSES,dtype=np.int64)) for _ in levels(data.k)]
    for keys,y in zip(data.inputs,data.paths,strict=True):
        for t,x in zip(tables,keys,strict=True):
            t[x][y] += 1
    return tuple(dict(t) for t in tables)


def forecast(tables,inputs,depth,alpha):
    check(0<=depth<len(tables) and alpha in ALPHA,"candidate")
    numerator = tables[0][()]+1
    denominator = int(numerator.sum())
    prob,best = [],[]
    for keys in inputs:
        a,b = numerator,denominator
        for step in range(1,depth+1):
            counts = tables[step].get(keys[step])
            if counts is None:
                continue
            scale = int(counts.sum())+alpha
            check(scale*b<=np.iinfo(np.int64).max,"integer mass overflow")
            a,b = counts*b+a*alpha,b*scale
        check(a.sum()==b and a.min()>0,"count conservation")
        prob.append(a/b)
        best.append(int(a.argmax()))
    return Output(np.stack(prob),np.array(best))


def error(prediction,y):
    loss = 1+(prediction.p**2).sum(axis=1)-2*prediction.p[np.arange(len(y)),y]
    return np.column_stack((prediction.best==y,loss))


def select(tables,valid):
    scores = {}
    for level,name in enumerate(levels(valid.k)):
        for alpha in (ALPHA if level else (4,)):
            o = forecast(tables,valid.inputs,level,alpha)
            avg = collapse(error(o,valid.paths),valid.tasks).mean(axis=0)
            scores[level,alpha] = float(avg[1])
    def best(depth):
        return min((k for k in scores if k[0]<=depth),key=lambda k:(scores[k],*k))
    return {"pair_best":best(2),"full_best":best(len(tables)-1)},scores


def original(data,native):
    x = data.pairs
    d = estimate(x,data.paths,len(x),COLUMNS,CLASSES,native)
    direct = decode(d)
    count = transitions(x,WORDS[data.paths])
    ids = hierarchy(count)[8]
    grouped = np.zeros((8,9),dtype=np.int64)
    np.add.at(grouped,ids,count)
    markov = recurrent(native.score(smooth(grouped))[ids])
    return dict(direct=direct,ward=markov)


def predictions(tables,legacy,chosen,hidden):
    check(hidden.paths is None,"unmasked evaluation")
    designs = {key:(i,4) for i,key in enumerate(levels(hidden.k))}
    designs.update(chosen)
    results = {name:forecast(tables,hidden.inputs,*params) for name,params in designs.items()}
    for name,table in legacy.items():
        x = hidden.pairs
        results[name] = Output(table.joint[x],table.best[x])
    copy = np.array([INDEX[h[1]*3] for h in hidden.inputs])
    results["copy"] = Output(np.eye(CLASSES)[copy],copy)
    return results
