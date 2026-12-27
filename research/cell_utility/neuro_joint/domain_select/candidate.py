"""Source records and deterministic, task-aligned validation for fixed temporal heads."""
from dataclasses import dataclass
from collections import Counter

import numpy as np
from scipy.linalg import cho_factor,cho_solve

from prefix import DOMAINS, Q, root
from ..amplitude.signals import check
from ..order_windows import order

REP=("now","lag","ema","pair","trace","overlap")
DIMS=(65,65,65,129,129,193)
WEIGHTS=("step","task","domain")
LABELS=tuple(f"{kind}_{w}" for kind in REP for w in WEIGHTS)
METRICS=("hit","balanced","macro")
CONTROL=("lag_step","lag_task","lag_domain","now_step","pair_step","majority")
RIDGE=4.


@dataclass(frozen=True)
class Fold:
    mode:str
    testing:np.ndarray
    training:tuple


@dataclass(frozen=True)
class Sample:
    y:np.ndarray
    task:np.ndarray
    domain:np.ndarray
    raw:np.ndarray
    lengths:np.ndarray


def data(groups,home,live):
    check(len(live)>0 and len(set(live))==len(live))
    episodes,y,sizes=order.sequence(groups,live)
    raw=np.array([r for episode in episodes for r in episode["features"]],dtype=np.uint8)
    lengths=np.array([len(e["features"]) for e in episodes])
    task=np.repeat(np.arange(len(live)),sizes)
    domain=np.array([int(key not in home) for key in live])[task]
    check(len(y)==len(raw)==sum(sizes)==lengths.sum() and (np.abs(y)==1).all())
    return Sample(y,task,domain,raw,lengths)


def inputs(raw,lengths,kinds):
    check(len(raw)==lengths.sum() and np.min(lengths)>0)
    now=raw.astype(float)
    lag=ema=None
    begins=np.cumsum(lengths)-lengths
    if any(k in ("lag","pair","trace","overlap") for k in kinds):
        lag=np.roll(now,1,axis=0)
        lag[begins]=0.
    if any(k in ("ema","trace") for k in kinds):
        ema=np.empty_like(now)
        for j in range(int(np.max(lengths))):
            where=begins[lengths>j]+j
            carry=np.rint(ema[where-1]*.5) if j else 0.
            ema[where]=carry+now[where]*(Q//2)
        ema/=Q
    return now,lag,ema


def design(features,kind):
    now,lag,ema=features
    choices={"now":(now,),"lag":(lag,),"ema":(ema,),"pair":(lag,now),"trace":(lag,ema)}
    columns=(lag,now,lag*now) if kind=="overlap" else choices[kind]
    return np.column_stack((*columns,np.ones(len(now))))


def split(live,sample):
    assignment=np.full(len(live),-1)
    kinds=np.unique(sample.domain)
    for d in kinds:
        tasks=np.unique(sample.task[sample.domain==d])
        for idx,j in enumerate(sorted(tasks,key=lambda i:root(["source-only-v1",live[i]]))):
            assignment[j]=idx%3
    check(np.min(assignment)>=0)
    cells=sample.domain*3+assignment[sample.task]
    unique=sorted(set(map(int,cells)))
    folds=[]
    for mode,div in [("other",3),("mix",1)]:
        groups=sorted(set(k//3 if div==3 else k%3 for k in unique))
        if len(groups)<2:
            continue
        for value in groups:
            test=(cells//3 if div==3 else cells%3)==value
            fit=tuple(k for k in unique if (k//3 if div==3 else k%3)!=value)
            check(test.any() and not test.all() and not np.any(np.isin(cells[test],fit)))
            folds.append(Fold(mode,test,fit))
    return cells,folds


def weights(sample,mode):
    if mode=="step":
        return np.ones(len(sample.y))
    sizes=np.bincount(sample.task)
    value=1./sizes[sample.task]
    if mode=="domain":
        domain_tasks=np.unique(np.c_[sample.task,sample.domain],axis=0)
        value/=np.bincount(domain_tasks[:,1])[sample.domain]
    else:
        check(mode=="task")
    return value*(len(sample.y)/value.sum())


def gram(z,y,weight=None):
    if weight is None:
        return z.T@z,z.T@y
    return z.T@(z*weight[:,None]),z.T@(y*weight)


def solve(g,b):
    a=g.copy()
    a.flat[::len(a)+1]+=RIDGE
    return cho_solve(cho_factor(a,lower=True),b)


def fit(sample,name,prepared=None):
    if name=="majority":
        return np.array([1. if sample.y.sum()>0 else -1.])
    kind,mode=name.split("_")
    if prepared is None:
        prepared=inputs(sample.raw,sample.lengths,(kind,))
    z=design(prepared,kind)
    return solve(*gram(z,sample.y,None if mode=="step" else weights(sample,mode)))


@dataclass(frozen=True)
class Stats:
    n:int
    tasks:int
    step:tuple
    task:tuple


def summarize(sample,z,cells):
    inv=1./np.bincount(sample.task)[sample.task]
    out={}
    for key in np.unique(cells):
        mask=cells==key
        a,b=z[mask],sample.y[mask]
        out[key]=Stats(len(a),len(np.unique(sample.task[mask])),gram(a,b),gram(a,b,inv[mask]))
    return out


def pooled(stats,training,mode):
    n=sum(stats[k].n for k in training)
    total=sum(stats[k].tasks for k in training)
    sizes=Counter()
    for k in training:
        sizes[k//3]+=stats[k].tasks
    gram0,rhs=stats[training[0]].step
    g,b=np.zeros_like(gram0),np.zeros_like(rhs)
    for k in training:
        if mode=="step":
            matrix,vector=stats[k].step
            factor=1.
        else:
            matrix,vector=stats[k].task
            factor=n/total if mode=="task" else n/(len(sizes)*sizes[k//3])
        g+=matrix*factor
        b+=vector*factor
    return solve(g,b)


def score(y,task,action):
    good=action==y
    sizes=np.bincount(task)
    hit=np.bincount(task,weights=good)
    macro=(hit[sizes>0]/sizes[sizes>0]).mean()
    balanced=np.mean([good[y==v].mean() for v in np.unique(y)])
    return list(map(float,(good.mean(),balanced,macro)))


def validation(sample,folds,z,stats,mode):
    outputs={}
    for fold in folds:
        test=fold.testing
        if mode=="majority":
            pred=1 if sample.y[~test].sum()>0 else -1
        else:
            p=pooled(stats,fold.training,mode)
            pred=np.sign(z[test]@p)
        outputs.setdefault(fold.mode,np.zeros(len(test)))[test]=pred
    result={}
    for method,pred in outputs.items():
        for d in np.unique(sample.domain):
            keep=sample.domain==d
            result[method+"_"+DOMAINS[d]]=score(sample.y[keep],sample.task[keep],pred[keep])
    return result


def rank(details):
    if not details:
        return None
    values=[v for scores in details.values() for v in scores]
    return [min(values),sum(values)/len(values)]


def choose(ranks):
    if all(r is None for r in ranks.values()):
        return "lag_step"
    check(all(v is not None for v in ranks.values()))
    return max(LABELS,key=lambda k:(*ranks[k],-DIMS[REP.index(k.split("_")[0])],-LABELS.index(k)))


def train(sample,live):
    cells,folds=split(live,sample)
    inputs_view=inputs(sample.raw,sample.lengths,REP)
    details={"majority":validation(sample,folds,None,None,"majority")}
    peak=0
    for kind,width in zip(REP,DIMS,strict=True):
        z=design(inputs_view,kind)
        check(z.shape==(len(sample.y),width))
        stats=summarize(sample,z,cells)
        peak=max(peak,sum(a.nbytes for state in stats.values() for a in state.step+state.task))
        for mode in WEIGHTS:
            details[kind+"_"+mode]=validation(sample,folds,z,stats,mode)
        del stats,z
    ranks={name:rank(result) for name,result in details.items()}
    name=choose({k:ranks[k] for k in LABELS})
    p=fit(sample,name,inputs_view)
    check(np.all(np.isfinite(p)))
    return dict(choice=name,ranks=ranks,selected=details[name],folds=len(folds),max_moment_bytes=peak)
