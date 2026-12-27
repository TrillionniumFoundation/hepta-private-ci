"""Exploratory upper bound on view differentiation for a binary action. Not a new test."""
import argparse
import ctypes as ct
from hashlib import sha256
import io
import itertools
import json
from pathlib import Path
import random

import numpy as np

from writers import Exemplars, FULL, TRA, PRICE, ensure, load_data, loss

MAX = 2**32-1


def advantage(x,y):
    shared = max(0,x+y)
    separate = max(0,x,y,x+y)
    return separate-shared


def qualify(entry):
    small = boundary = controls = 0
    for a,b,c,e in itertools.product(range(-12,13),range(-12,13),range(6),range(6)):
        got = entry(max(a,0),max(-a,0),max(b,0),max(-b,0),c,e)
        best = min(advantage(i,j) for i in range(a-e,a+e+1) for j in range(b-e,b+e+1))
        ensure(got==max(0,best-c),"exhaustive profiles")
        small+=1
    rng = random.Random(4177)
    for _ in range(25000):
        args = [rng.choice([0,1,MAX,MAX-1,rng.randrange(MAX+1)]) for _ in range(6)]
        a,b,c,d,h,e = args
        x,y = a-b,c-d
        direct = max(0,min(x,-y),min(-x,y))
        ensure(entry(*args)==max(direct-h-e,0),"full range")
        boundary+=1
    for i in range(6):
        for v in (MAX+1,2**64-1):
            r = [0]*6
            r[i] = v
            ensure(entry(*r)==MAX+1,"invalid")
            controls+=1
    return {"exhaustive":small,"boundary_random":boundary,"invalid":controls}


def audit(entry, clf, images, labels):
    partial = clf.first(images)
    full = clf.predict(images,FULL)
    gains = loss(partial,labels)-loss(full,labels)-PRICE
    top = partial.max(axis=2)
    net = np.zeros((4,7),dtype=np.int64)
    counts = np.zeros_like(net)
    for t in range(1,8):
        for j in range(4):
            values = gains[j,top[j]==t]
            counts[j,t-1],net[j,t-1] = len(values),int(values.sum())
    # A policy also allowed to observe the mask can separate positive from
    # negative strata. These are target-label optima and are not deployable.
    together = int(np.maximum(0,net.sum(axis=0)).sum())
    separate = int(np.maximum(0,net).sum())
    half = np.vstack([net[0],net[1:].sum(axis=0)])
    split = int(np.maximum(0,half).sum())
    hierarchy = []
    flexible = []
    for i in range(7):
        for pair,acc in ((half[:,i],hierarchy), ((int(net[:,i].clip(min=0).sum()),
                                                 int(net[:,i].clip(max=0).sum())),flexible)):
            x,y = map(int,pair)
            benefit = entry(max(0,x),max(0,-x),max(0,y),max(0,-y),0,0)
            ensure(benefit == advantage(x,y),"split benefit")
            acc.append(benefit)
    ensure(sum(flexible)==separate-together and sum(hierarchy)==split-together,"decomposition")
    return {"images":len(images),"counts_by_vote":counts.tolist(),"net_units_by_vote":net.tolist(),
            "best_pooled_gain_units":together,"best_view_gain_units":separate,
            "split_top_vs_other_gain_by_vote":hierarchy,"oracle_split_gain_by_vote":flexible,
            "additional_view_ceiling_per_decision":(separate-together)/(98*gains.size),
            "best_paid_risk_if_pooled":(int(loss(partial,labels).sum())-together)/(98*gains.size),
            "best_paid_risk_if_separate":(int(loss(partial,labels).sum())-separate)/(98*gains.size)}


def study(file,lib):
    entry = ct.CDLL(str(lib.resolve(strict=True))).split_value
    entry.argtypes = [ct.c_uint64]*6
    entry.restype = ct.c_uint64
    raw=file.read_bytes()
    ensure(sha256(raw).hexdigest()==TRA,"dataset")
    data=np.loadtxt(io.BytesIO(raw),delimiter=",",dtype=np.int64)
    x,y=load_data()
    clf=Exemplars(x,y)
    return {"scope":"exploratory outcome-dependent upper bounds only", "price_units":PRICE,
            "library":sha256(lib.read_bytes()).hexdigest(),"checks":qualify(entry),
            "source_fit":audit(entry,clf,x[800:1300],y[800:1300]),
            "source_remainder":audit(entry,clf,x[1300:],y[1300:]),
            "other_writers":audit(entry,clf,data[:,:64],data[:,64])}


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target",type=Path)
    parser.add_argument("library",type=Path)
    args=parser.parse_args()
    print(json.dumps(study(args.target,args.library),indent=2,sort_keys=True))
