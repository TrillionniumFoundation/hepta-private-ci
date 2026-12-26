"""Five matched predictors, held-out tasks inside training only, exact support enumeration."""
from time import perf_counter_ns

import numpy as np
from scipy.linalg import solve
from scipy.linalg.blas import dsyrk

from prefix import root
from ..model import check
from ..native_edit.update import mixed_moment
from ..reduction.edit.compact.update import estimate
from ..reduction.range.codecs import contract
from ..teacher_transfer.streams import interleave


HEADS = ("structure","lexical","both","interaction","residual")
SIZE = (65,257,321,241,241)
PENALTY = 1e-4
FOLDS = 5
D = len(HEADS)
UNIFORM = np.full(D,1./D)


def task_ids(a,b,meta):
    check(list(a)==list(b),"roster")
    sizes = [2*(min(len(interleave(a[k])),len(interleave(b[k])))//2) for k in a]
    check(sum(sizes)==meta["rows"] and root(sizes)==meta["allocation_digest"] and min(sizes)>0,
          "allocation")
    return np.repeat(np.arange(len(sizes)),sizes)


def weights(ids):
    _,inv = np.unique(ids,return_inverse=True)
    bins = np.bincount(inv)
    return 1./(len(bins)*bins[inv])


def mixtures(p,y,ids):
    check(p.shape==(len(ids),D) and y.shape==(len(ids),) and np.all((p>=0.)&(p<=1.)),"OOF")
    w = weights(ids)
    g = p.T@(p*w[:,None])+PENALTY*np.eye(D)
    h = p.T@(y*w)+PENALTY*UNIFORM
    def objective(a):
        return float(w@((p@a-y)**2)+PENALTY*((a-UNIFORM)**2).sum())
    best = float("inf")
    chosen = None
    count = 0
    for mask in range(1,1<<D):
        subset = np.flatnonzero(mask&(1<<np.arange(D)))
        n = len(subset)
        kkt = np.ones((n+1,n+1))
        kkt[:n,:n],kkt[-1,-1] = g[np.ix_(subset,subset)],0.
        solution = np.linalg.solve(kkt,np.r_[h[subset],1.])[:-1]
        if solution.min() < -1e-10:
            continue
        count += 1
        a = np.zeros(D)
        a[subset] = np.maximum(0.,solution)
        a /= a.sum()
        value = objective(a)
        if value<best:
            best,chosen = value,a
    check(chosen is not None,"simplex")
    grad = g@chosen-h
    offset = float(grad@chosen)
    err = float(max(abs(chosen.sum()-1.),offset-grad.min(),
                    np.max(abs(grad[chosen>1e-10]-offset))))
    controls = min(objective(v) for v in [*np.eye(D),UNIFORM])
    check(err<1e-9 and best<=controls+1e-12,"simplex optimality")
    losses = w@((p-y[:,None])**2)
    selector = int(np.argmin(losses))
    state = dict(alpha=chosen,index=np.array([selector],np.int64),
                 rate=np.array([y.astype(float).mean()]))
    audit = dict(alpha=chosen.tolist(),chosen=HEADS[selector],feasible=count,
                 kkt=err,objective=best,control=controls,stack=float(w@((p@chosen-y)**2)),
                 uniform=float(w@((p@UNIFORM-y)**2)),losses=losses.tolist())
    return state,audit


def inputs(core,x,p,hi):
    contract(x)
    z,q = core.features(x,p,hi)
    base = np.ones((len(x),1))
    fields = (np.c_[base,x[:,:64]],np.c_[base,x[:,64:]],np.c_[base,x],z.astype(float),z)
    check(tuple(a.shape[1] for a in fields)==SIZE and np.all(z[:,0]==1.),"features")
    return fields,q


def head(a,y,q,j):
    if j==4:
        return estimate(mixed_moment(a,y-q))
    x = np.ascontiguousarray(a,float)
    return estimate((dsyrk(1.,x.T,lower=0),x.T@y.astype(float)))


def output(a,q,beta,j):
    return np.clip((q if j==4 else 0.)+a@beta,0.,1.)


def oof(fields,q,y,ids):
    folds = ids%FOLDS
    out = np.full((len(ids),D),np.nan)
    assignments = np.zeros(len(ids),np.int64)
    for fold in range(FOLDS):
        split = folds==fold
        test = np.unique(ids[split])
        check(len(test) and not np.intersect1d(test,ids[~split]).size,"fold overlap")
        for j,a in enumerate(fields):
            beta = head(a[~split],y[~split],q[~split],j)
            out[split,j] = output(a[split],q[split],beta,j)
        assignments += split
    check(np.isfinite(out).all() and np.all(assignments==1),"OOF coverage")
    return out


def train(core,x,y,ids,p,hi,reference):
    start = perf_counter_ns()
    fields,q = inputs(core,x,p,hi)
    split = perf_counter_ns()
    matrix = oof(fields,q,y,ids)
    choose = perf_counter_ns()
    state,audit = mixtures(matrix,y,ids)
    fit_time = perf_counter_ns()
    full_time = {}
    for j,(a,name) in enumerate(zip(fields,HEADS,strict=True)):
        t = perf_counter_ns()
        state[name] = head(a,y,q,j)
        full_time[name] = perf_counter_ns()-t
    end = perf_counter_ns()
    check(np.array_equal(state["residual"],reference),"legacy fit")
    dbl = head(fields[3],y-q,q,3)
    audit["double_beta"] = float(np.max(abs(dbl-reference)))
    audit["double_probability"] = float(np.max(abs(output(fields[4],q,dbl,4)-
                                                   output(fields[4],q,reference,4))))
    timing = dict(inputs=split-start,folds=choose-split,selection=fit_time-choose,
                  refit=end-fit_time,heads=full_time,total=end-start,audit=perf_counter_ns()-end)
    return state,audit,timing


def predict(core,x,p,hi,state):
    fields,q = inputs(core,x,p,hi)
    values = {name:output(a,q,state[name],j) for j,(name,a) in enumerate(zip(HEADS,fields,strict=True))}
    matrix = np.column_stack(list(values.values()))
    values.update(selected=matrix[:,int(state["index"][0])],uniform=matrix@UNIFORM,
                  stack=np.clip(matrix@state["alpha"],0.,1.),constant=np.full(len(x),state["rate"][0]))
    return values
