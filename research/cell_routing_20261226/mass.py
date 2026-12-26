"""Reweight a new source and reselect features with normalized sufficient statistics."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from compact import D, RIDGE, q24, score
from construct import STAGES, WIDTH, dictionary, packed, pair_matrix
from construct_eval import check as check_prior
from construct_fit import digest, prepare
from optimizers import infer
from prefix import DOMAINS, HERE, require

RATIOS = {"same":1.0,"double":2.0,"quad":4.0,"half":0.5}
FILES = ("MASS_PLAN.md","mass.py","construct_lock.json","construct_eval.py","construct_fit.py",
         "construct.py","optimizers.py","compact.py","prefix.py","sources.json")


class Mass:
    def __init__(self, newer, ratio):
        self.mark = packed(newer[:,None])[0]
        self.delta = ratio-1
        self.scale = len(newer)/(len(newer)+self.delta*self.mark.bit_count())
        require(ratio>0 and 0 < self.mark.bit_count() < len(newer), "mass")

    def product(self,rows,columns):
        # |old| + rho |new| = |total| + (rho-1) |new|.
        z = np.empty((len(rows),len(columns)),dtype=float)
        for j,c in enumerate(columns):
            mark = c & self.mark
            a = np.fromiter(((c&v).bit_count() for v in rows), float, len(rows))
            if self.delta and mark:
                a += self.delta*np.fromiter(((mark&v).bit_count() for v in rows),float,len(rows))
            z[:,j] = a*self.scale
        return z


def weighted(data,ratio):
    cols,labels,features = dictionary(data.x)
    require(len(labels) >= WIDTH, "hidden dictionary")
    counts = Mass(data.teacher==2,ratio)
    y = packed(np.eye(data.actions,dtype=np.uint8)[data.y])
    a = counts.product(cols,cols) + RIDGE*np.eye(D)
    b = counts.product(cols,y)
    require(abs(a[-1,-1]-RIDGE-len(data.y)) < 1e-8, "constant mass")
    cross = counts.product(features,cols)
    rhs = counts.product(features,y)
    norm = cross[:,-1]+RIDGE
    res = rhs-cross@np.linalg.solve(a,b)
    pivot = norm - np.sum(cross*np.linalg.solve(a,cross.T).T,axis=1)
    active = np.ones(len(labels),dtype=bool)
    chosen = []
    for level in range(1,WIDTH+1):
        require(np.min(pivot[active]) >= RIDGE-1e-8, "positive pivot")
        value = np.sum(res*res,axis=1)/(2*pivot)
        value[~active] = -np.inf
        j = int(value.argmax())
        active[j] = False
        chosen.append(labels[j])
        col = cross[j]
        v = np.linalg.solve(a,col)
        link = counts.product(features,[features[j]]).ravel()
        innovation = link-cross@v
        s = norm[j]-col@v
        require(abs(s-pivot[j]) < 1e-8, "Schur pivot")
        res -= innovation[:,None]*(res[j]/s)
        pivot -= innovation**2/s
        pivot[~active] = RIDGE
        a = np.block([[a,col[:,None]],[col[None,:],norm[j:j+1,None]]])
        b = np.vstack((b,rhs[j]))
        cross = np.column_stack((cross,link))
        if level in STAGES:
            theta = np.linalg.solve(a,b)
            yield level,[theta[:D],pair_matrix(chosen,D),theta[D:]]


def select(records,ref):
    def quality(key):
        v = records[key]
        loss = min(v[t]-ref[t] for t in ("old","new"))
        return loss, v["old"]+v["new"], -key[1], -list(RATIOS).index(key[0])
    return max(records,key=quality)


def panel(data,dev,prior,ref,order):
    start = clock()
    records, snaps, predictions, costs = {}, {}, {}, {}
    for key in order:
        t = clock()
        def steps():
            yield 0,[prior]
            yield from weighted(data,RATIOS[key])
        for k,params in steps():
            tag = key,k
            pred = infer(dev.x,params)
            snaps[tag] = [p.copy() for p in params]
            predictions[tag] = pred
            records[tag] = score(dev,pred)
        costs[key] = clock()-t
    choice = select(records,ref)
    elapsed = clock()-start
    return records, snaps, predictions, choice, elapsed, costs


def baseline(z):
    r = z["arms"]["full_bp"]
    return r["metrics"][str(r["selected"])]


def encode(pair):
    return pair[0]+"_"+str(pair[1])


def main(root,folder):
    folder.mkdir(exist_ok=False)
    z = check_prior()
    saved = dict(source={f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES})
    for d in DOMAINS:
        cols,data,dev,prior = prepare(root,d)
        ref = baseline(z[d])
        values, weights, preds, key, *_ = panel(data,dev,prior,ref,tuple(RATIOS))
        unit = z[d]["arms"]["greedy"]
        for k in (0,*STAGES):
            require(unit["metrics"][str(k)] == values["same",k] and
                    unit["digest"][str(k)] == digest(weights["same",k]), "original")
        arrays = {}
        for pair,params in weights.items():
            for j,p in enumerate(params):
                arrays[encode(pair)+"_"+str(j)] = p
            if len(params)>1:
                w,u,v = params
                mass = np.where(data.teacher==2, RATIOS[pair[0]],1.)
                mass *= len(mass)/mass.sum()
                zz = np.column_stack((data.x,np.maximum(data.x@u,0)))
                yy = np.eye(data.actions)[data.y]
                dense = np.linalg.solve(zz.T@(zz*mass[:,None])+RIDGE*np.eye(zz.shape[1]),
                                        zz.T@(yy*mass[:,None]))
                require(np.max(np.abs(dense-np.vstack((w,v)))) < 1e-8, "dense weighted readout")
                q24(dense)
        np.savez(folder/(d+".npz"),**arrays)
        deletions = Counter()
        for g in np.unique(dev.group):
            keep = dev.group!=g
            reduced = dev.subset(keep)
            new = {pair:score(reduced,p[keep]) for pair,p in preds.items()}
            deletions[encode(select(new,ref))] += 1
        selected = {}
        for tag in RATIOS:
            keys = [(tag,k) for k in (0,*STAGES)]
            selected[tag] = encode(max(keys,key=lambda p:values[p]["old"]+values[p]["new"]))
        saved[d] = dict(columns=cols, metrics={encode(p):v for p,v in values.items()},
                        selected=selected, choice=encode(key), removed=deletions,
                        digest={encode(p):digest(v) for p,v in weights.items()})
    print(json.dumps(saved,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
