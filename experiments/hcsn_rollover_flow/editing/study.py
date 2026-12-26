"""QVI/HX edit benchmark on retained development rows only. Single-thread CPU."""
from __future__ import annotations
import os
for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[name] = "1"
import argparse
import json
from pathlib import Path
import platform
import statistics
import sys
from time import perf_counter

import numpy as np
import scipy
from scipy.interpolate import CubicHermiteSpline
from scipy.spatial.distance import cdist
import sklearn
from sklearn.model_selection import StratifiedKFold
from threadpoolctl import threadpool_limits
from replay import compare, load, locate, replay, PINS
from local import acc, append, cg, correct, gate, null_edit, ridge, rls, softmax_bp
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from theory.hx import HX

SEED = 721338
RIDGE = .1
WIDTH = 128


def timed(f, count=5):
    value = f()
    samples=[]
    for _ in range(count):
        start = perf_counter()
        value = f()
        samples.append(1e3*(perf_counter()-start))
    return value, float(statistics.median(samples))


def normalize(x, fit):
    sigma = np.maximum(1e-8, x[fit].std(0))
    return (x - x[fit].mean(0)) / sigma


def add_bias(x):
    return np.column_stack((x / np.sqrt(x.shape[1]), np.ones(len(x))))


def table(model):
    knots = np.linspace(0., .75, 1025)
    a,p,da,dp = model.channels(knots)
    return CubicHermiteSpline(knots,np.column_stack((a,p)),np.column_stack((da,dp)),extrapolate=False)


def random_map(z, seed, lut, width=WIDTH):
    rng = np.random.default_rng(seed)
    weight = rng.normal(size=(z.shape[1],width)) / np.sqrt(z.shape[1])
    bias = rng.normal(scale=.2,size=width)
    raw = z @ weight + bias
    x = .22 + .51*np.tanh(raw)
    a,p = np.moveaxis(lut(np.maximum(0., x)), -1, 0)
    return x,a,p,raw


def design(trail, train, seed, lut, width=WIDTH):
    z = normalize(trail, train)
    _,a,p,_ = random_map(z, seed, lut, width)
    return add_bias(normalize(np.column_stack((a,p)),train))


def methods(x, trail, head, train, seed, lut):
    z = normalize(trail,train)
    m,a,p,r = random_map(z,seed,lut)
    rows = {
        'input40': x, 'native8':head, 'trace32':trail,
        'signed128':m, 'call128':a,'risk128':p,
        'relu256':np.column_stack((np.maximum(0,r),np.maximum(0,-r))),
        'hx256':np.column_stack((a,p)),
    }
    return {k:add_bias(normalize(v,train)) for k,v in rows.items()}


def cost(z,y,w):
    return float(np.sum((z@w-y)**2)+RIDGE*np.sum(w*w))


def ordinary(x, tr, h, logits, y, fold, ids, lut):
    test = ids==fold
    train = ~test
    Y = np.eye(10)[y[train]]
    result = []
    rows = methods(x,tr,h,train,SEED+fold,lut)
    for name,Z in rows.items():
        u = Z[train]
        ref,ms = timed(lambda:ridge(u,Y,RIDGE))
        result.append(dict(method=name+"-ridge",width=u.shape[1],acc=acc(Z[test] @ ref,y[test]),
                           solve_ms=ms,ratio=1.))
        if name=='hx256':
            for steps in (4,12,40):
                w,ms = timed(lambda:cg(u,Y,RIDGE,steps))
                result.append(dict(method='hx256-cg'+str(steps),width=u.shape[1],
                    acc=acc(Z[test] @ w,y[test]),solve_ms=ms,ratio=cost(u,Y,w)/cost(u,Y,ref)))
            w,ms = timed(lambda:softmax_bp(u,Y,.1),3)
            result.append(dict(method='hx256-ce',width=u.shape[1],acc=acc(Z[test]@w,y[test]),solve_ms=ms))
        if name in ('input40','trace32','native8'):
            dist = cdist(Z[test],u,metric="sqeuclidean")
            prediction = np.eye(10)[y[train][np.argpartition(dist,4,axis=1)[:,:5]]].sum(axis=1)
            result.append(dict(method=name+"-5nn",width=u.shape[1],acc=acc(prediction,y[test])))
            def kernel():
                K = np.exp(-.5*cdist(u,u,'sqeuclidean'))
                np.fill_diagonal(K,1.+RIDGE)
                return scipy.linalg.cho_solve(scipy.linalg.cho_factor(K),Y)
            coef,ms=timed(kernel,3)
            result.append(dict(method=name+"-rbf",width=len(u),
                               acc=acc(np.exp(-.5*dist)@coef,y[test]),solve_ms=ms))
    result.append(dict(method='original',width=9,acc=acc(logits[test],y[test])))
    return result


def continual(tr, y, fold, ids, lut):
    test = ids==fold
    calib = ids==(fold+1)%5
    train = ~test & ~calib
    Z = design(tr,calib,SEED+fold,lut)
    d = Z.shape[1]
    Y = np.eye(10)[y]
    order = np.random.default_rng(SEED+fold).permutation(10).reshape(5,2)
    gram = RIDGE*np.eye(d)
    rhs = np.zeros((d,10))
    history = {k:[] for k in ['cumulative','last_only','gradient_latest']}
    timing = {k:[] for k in history}
    gd = np.zeros_like(rhs)
    for i,pair in enumerate(order):
        ix = train & np.isin(y,pair)
        z,t = Z[ix],Y[ix]
        def update():
            g,b = gram+z.T@z, rhs+z.T@t
            return g,b,scipy.linalg.cho_solve(scipy.linalg.cho_factor(g),b)
        (gram,rhs,w),ms = timed(update)
        fresh,ms2 = timed(lambda:ridge(z,t,RIDGE))
        def adapt():
            # Conjugate gradients on the current batch with a proximal prior at previous w.
            return gd + cg(z,t-z@gd,RIDGE,12)
        gd,ms3 = timed(adapt)
        for name,weights,elapsed in [('cumulative',w,ms),('last_only',fresh,ms2),('gradient_latest',gd,ms3)]:
            row = []
            for old in order[:i+1]:
                mask=test & np.isin(y,old)
                row.append(acc(Z[mask]@weights,y[mask]))
            history[name].append(row)
            timing[name].append(elapsed)
    batch = ridge(Z[train],Y[train],RIDGE)
    difference = float(np.max(np.abs(w-batch)))
    if difference>1e-8:
        raise ArithmeticError("joint and cumulative solutions diverged")
    result = dict(order=order.tolist(),max_weight_error=difference)
    for name,log in history.items():
        result[name] = dict(pair_accuracy=log,ms=float(sum(timing[name])),final_macro=float(np.mean(log[-1])),
                       forgetting=float(np.mean([max(row[j] for row in log[j:])-log[-1][j]
                                                 for j in range(len(log)-1)])))
    return result


def edits(tr, y, fold, ids, lut):
    test = ids==fold
    guard = ids==(fold+1)%5
    reservoir = ids==(fold+2)%5
    train = ~test & ~guard & ~reservoir
    Z = design(tr,train,SEED+fold,lut)
    Y = np.eye(10)[y]
    z,t = Z[train],Y[train]
    w,p = rls(z,t,RIDGE)
    rng = np.random.default_rng(SEED+fold)
    errors = np.nonzero(reservoir & ((Z@w).argmax(1)!=y))[0]
    sel = rng.permutation(errors)[:12]
    if not len(sel):
        raise ArithmeticError("no edit targets")
    k,target = Z[sel], Y[sel]
    protected = z[rng.permutation(len(z))[:64]]
    (proposal,p1),update_ms=timed(lambda:append(w,p,k,target),9)
    reference,full_ms=timed(lambda:ridge(np.vstack((z,k)),np.vstack((t,target)),RIDGE),9)
    compromised = np.roll(target,1,axis=1)
    bad,cov = rls(np.vstack((z,k)),np.vstack((t,compromised)),RIDGE)
    replacement,relabel_ms=timed(lambda:correct(bad,cov,k,compromised,target),9)
    # Numerical transaction checks: the previous (w,p) remains immutable on rejection.
    delta = float(np.max(np.abs(reference-proposal)))
    relabel = float(np.max(np.abs(reference-replacement)))
    covariance = float(np.max(np.abs(p1-cov)))
    if max(delta,relabel,covariance)>1e-8:
        raise ArithmeticError("edit identity failed")
    v,accepted = gate(w,np.full_like(w,np.nan),Z[guard],y[guard],k,y[sel])
    if accepted or not np.array_equal(v,w):
        raise ArithmeticError("nonfinite proposal passed validation")
    exact,free = null_edit(w,protected,k,target)
    frozen,other = null_edit(w,z,k,target)
    outcomes = {}
    baseline = Z[test]@w
    for name,candidate in [('base',w),('append',proposal),('null64',exact),('null_all',frozen)]:
        selected,ok = gate(w,candidate,Z[guard],y[guard],k,y[sel])
        outcomes[name] = dict(success=acc(k@candidate,y[sel]),holdout=acc(Z[test]@candidate,y[test]),
             drift=float(np.mean((Z[test]@candidate).argmax(1)!=baseline.argmax(1))),
             max_protected=float(np.max(np.abs(protected@(candidate-w)))),
             accepted=bool(ok),after_gate=acc(Z[test]@selected,y[test]),
             guard=acc(Z[guard]@candidate,y[guard]))
    return dict(edits=len(k),errors=len(errors),append_ms=update_ms,relabel_ms=relabel_ms,refit_ms=full_ms,
                weight_error=delta,relabel_error=relabel,covariance_error=covariance,
                nullity64=free,nullity_all=other,outcomes=outcomes)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fixtures')
    parser.add_argument('--output',type=Path,default=Path('qvi_edit.json'))
    args=parser.parse_args()
    base = locate(args.fixtures)
    model=HX()
    lut,build_ms=timed(lambda:table(model))
    grid=np.linspace(-.29,.73,50017)
    error=float(np.max(np.abs(np.column_stack(model.channels(grid)[:2])-lut(np.maximum(grid,0.)))))
    if error>1.e-9:
        raise ArithmeticError("interpolation changed the financial operator")
    data=dict(pins=PINS,seed=SEED,penalty=RIDGE,python=platform.python_version(),
              numpy=np.__version__,scipy=scipy.__version__,sklearn=sklearn.__version__,
              lut=dict(ms=build_ms,max_grid_error=error),models={})
    for tag in ('trained_raw','trained_anchored_folded'):
        x,y,repeats,w,reference=load(base,tag)
        (trail,h,logits,stats),ms=timed(lambda:replay(x,w,repeats),3)
        stats=compare(tag,y,logits,reference,stats)
        tr=trail[:,9::10,:].reshape(len(y),32)
        X=x.reshape(len(y),40)
        ids=np.empty(len(y),dtype=int)
        for j,(_,te) in enumerate(StratifiedKFold(5,shuffle=True,random_state=SEED).split(X,y)):
            ids[te]=j
        _,feature_ms=timed(lambda:design(tr[ids!=0],slice(None),SEED,lut))
        results=dict(parity=stats,full_replay_ms=ms,train_fold_design_ms=feature_ms,folds=[])
        for f in range(5):
            item=dict(fold=f,ordinary=ordinary(X,tr,h,logits,y,f,ids,lut),
                      continual=continual(tr,y,f,ids,lut),edits=edits(tr,y,f,ids,lut))
            results['folds'].append(item)
            print(tag,f,flush=True)
        data['models'][tag]=results
    args.output.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    with threadpool_limits(limits=1):
        main()
