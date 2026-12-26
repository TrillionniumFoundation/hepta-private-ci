"""Shared first-action head, proxy count and slot heads, filtered sequence reuse."""
from collections import Counter,defaultdict
from dataclasses import dataclass

import numpy as np

from ...data import require
from .schema import LIMIT,proxy


def ridge(x,y,k):
    require(len(x)==len(y),"supervision")
    if not len(x):
        return None
    return np.linalg.solve(x.T@x+4.*np.eye(x.shape[1]),x.T@np.eye(k)[y])


def matrices(rows):
    x = np.array([r.x for r in rows],float)
    return np.c_[x[:,:320],np.ones(len(rows))],np.c_[x,np.ones(len(rows))]


def design(x,first,schema):
    return np.c_[x,[[float(k==v) for k in schema.reads] for v in first]]


@dataclass(repr=False)
class Model:
    schema: object
    basic: np.ndarray
    first: np.ndarray
    count: np.ndarray
    positions: list
    options: dict
    support: Counter

    def arrays(self):
        return [w for w in (self.basic,self.first,self.count,*self.positions) if w is not None]


def train(rows,schema):
    pairs = proxy(rows,schema)
    valid = [i for i,r in enumerate(rows) if schema.valid(r.target)]
    y = [schema.names.index(rows[i].target[0])+1 if rows[i].target else 0 for i in valid]
    short,x = matrices(rows)
    basic,first = [ridge(m[valid],y,len(schema.names)+1) for m in (short,x)]
    targets = list(pairs.values())
    seq = design(x[list(pairs)], [p[0] for p in targets],schema)
    count = ridge(seq,[len(p)-1 for p in targets],LIMIT)
    heads = []
    for j in range(1,LIMIT):
        ok = [i for i,t in enumerate(targets) if len(t)>j]
        heads.append(ridge(seq[ok],[schema.reads.index(targets[i][j]) for i in ok],len(schema.reads)))
    options = defaultdict(list)
    support = Counter(targets)
    for t in sorted(support,key=lambda t:(-support[t],t)):
        options[t[0],len(t)].append(t)
    return Model(schema,basic,first,count,heads,dict(options),support)


def decode(model,first,length,scores,hint):
    single = () if first is None else (first,)
    keys = ("single","twice","repeat","slots","reuse","shape")
    out = dict.fromkeys(keys,single)
    if first not in model.schema.reads:
        return out
    out["twice"] = single*2
    out["repeat"] = single*length
    out["slots"] = (first,*(first if z is None else model.schema.reads[int(z.argmax())]
                            for z in scores[:length-1]))
    candidates = model.options.get((first,length),())
    if candidates:
        def value(t):
            return sum(0. if z is None else z[model.schema.reads.index(v)]
                       for v,z in zip(t[1:],scores))
        out["reuse"] = max(candidates,key=value)
    if first=="get_details_by_id" and hint is not None:
        out["shape"] = single*max(1,min(LIMIT,hint))
    require(all(model.schema.valid(t) and t[0]==first for t in out.values()),"method policy")
    return out


def heads(model,x,first):
    seq = design(x,first,model.schema)
    length = (seq@model.count).argmax(1)+1
    scores = [seq@h if h is not None else [None]*len(x) for h in model.positions]
    return length,list(zip(*scores,strict=True))


def predict(model,rows):
    short,x = matrices(rows)
    names = (None,*model.schema.names)
    initial = [names[j] for j in (x@model.first).argmax(1)]
    lengths,scores = heads(model,x,initial)
    result = defaultdict(list)
    result["base"] = [(names[j],) if j else () for j in (short@model.basic).argmax(1)]
    for i,(name,z,m) in enumerate(zip(initial,lengths,scores,strict=True)):
        for key,output in decode(model,name,int(z),m,rows[i].hint).items():
            result[key].append(output)
    require(all(model.schema.valid(t) for seq in result.values() for t in seq),"prediction legality")
    return dict(result)


def proxy_accuracy(model,rows):
    """Diagnostic conditioned on the observed first read, never used at test time."""
    pairs = proxy(rows,model.schema)
    _,x = matrices(rows)
    targets = list(pairs.values())
    first = [p[0] for p in targets]
    z,v = heads(model,x[list(pairs)],first)
    accuracy = Counter()
    for t,n,scores in zip(targets,z,v,strict=True):
        for k,guess in decode(model,t[0],int(n),scores,None).items():
            if k!="shape":
                accuracy[k] += int(guess==t)
    return dict(reads=len(targets),sequences=len(set(targets)),length_correct=int(sum(
            n==len(t) for n,t in zip(z,targets,strict=True))),
            length_histogram=[sum(len(p)==j for p in targets) for j in range(1,LIMIT+1)],
            slot_support=[sum(len(p)>=j for p in targets) for j in range(1,LIMIT+1)],
            exact=dict(accuracy))
