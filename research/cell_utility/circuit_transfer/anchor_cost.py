"""One fixed training objective, rounded outputs and a common post-check."""
from fractions import Fraction as F
from itertools import permutations
from pathlib import Path
import json
import sys
import time
import numpy as np

import anchor_score as v
from anchor_score import a,s,text,check

METHODS = ("direct","bp","cg")
LIMIT = {"direct":1,"bp":4096,"cg":256}


def direct(x,y,reg):
    yield a.ridge(x,y,reg)


def bp(x,y,reg):
    eta = .01
    m,b,w = np.zeros((3,x.shape[1]))
    for i in range(1,LIMIT["bp"]+1):
        g = 2*(x.T@(x@w-y)+reg*w)
        m = .9*m+.1*g
        b = .999*b+.001*g*g
        w -= eta*m/(1.-.9**i)/(np.sqrt(b/(1.-.999**i))+1.e-8)
        yield w
        if i in (256,512,1024,2048):
            eta /= 5


def cg(x,y,reg):
    r = x.T@y
    d = r.copy()
    w = np.zeros_like(d)
    for i in range(LIMIT["cg"]):
        if not r.any():
            yield w
            continue
        gd = x.T@(x@d)+reg*d
        n = r@r
        step = n/(d@gd)
        w += step*d
        yield w
        new = r-step*gd
        d = new+((new@new)/n)*d
        r = new


def run_steps(batch,reg,method):
    f = dict(direct=direct,bp=bp,cg=cg)[method]
    return zip(*(f(x,y,reg) for x,y in zip(batch.design,batch.targets())))


def measure(batch,reg,weights):
    rounded = tuple(w.astype("<f4") for w in weights)
    f,n = 0.,0.
    for x,y,w in zip(batch.design,batch.targets(),rounded):
        val,g = a.objective(x,y,w.astype(float),reg)
        f += val
        n += g@g
    check(f>0 and np.isfinite(n),"finite objective")
    ratio = float(n/(4*reg*f))
    return rounded,float(f),ratio


def iteration(batch,reg,method):
    for t,w in enumerate(run_steps(batch,reg,method),1):
        final,loss,r = measure(batch,reg,w)
        if r<=1.e-4:
            break
    return dict(steps=t,hash=a.digest(final),loss=loss,ratio=r,passed=r<=1.e-4),final


def at(batch,reg,method,n):
    steps = run_steps(batch,reg,method)
    for _ in range(n):
        w = next(steps)
    return measure(batch,reg,w)


def search(root):
    lock = v.choice()
    engine = s.h.Engine(root)
    out = {}
    for feature in a.FEATURES:
        batch,_ = a.data(engine,feature)
        val = a.features(engine,v.fresh(),feature)
        chosen = lock[feature]["direct"]
        trials = []
        for reg in a.LAMBDAS:
            cases = {}
            for method in METHODS:
                rec,w = iteration(batch,reg,method)
                if reg==chosen["reg"]:
                    z = a.actions(a.logits(val,w),chosen["cut"])
                    if method=="direct":
                        check(a.digest(w)==chosen["hash"],"locked baseline")
                        baseline = z
                    rec.update(changed=2*int((z!=baseline).sum()),counts=a.counts(val.label,z))
                cases[method] = rec
            trials.append(dict(reg=reg,arms=cases))
            print(feature,reg,[(t["steps"],t["passed"],"%.1e"%t["ratio"]) for t in cases.values()],
                  file=sys.stderr,flush=True)
        out[feature] = trials
    return out


def timing(root,records):
    engine = s.h.Engine(root)
    saved = {}
    for feature in a.FEATURES:
        rows = []
        for i,order in enumerate(permutations(METHODS)):
            start = v.clock()
            batch = a.features(engine,text.examples("train",text.SOURCES),feature)
            common = v.elapsed(start)
            data = []
            for j in range(4):
                k = (i+j)%4
                reg = a.LAMBDAS[k]
                times = {}
                for method in order:
                    target = records[feature][k]["arms"][method]
                    t = v.clock()
                    w,loss,r = at(batch,reg,method,target["steps"])
                    times[method] = v.elapsed(t)
                    check(a.digest(w)==target["hash"] and loss==target["loss"] and
                          r==target["ratio"],"measured iterate")
                data.append(dict(reg=reg,ns=times))
            rows.append(dict(common=common,order=order,data=data))
        saved[feature] = rows
        print(feature,"complete",file=sys.stderr,flush=True)
    return saved


if __name__=="__main__":
    op,root = sys.argv[1:3]
    if op=="search":
        results = search(Path(root))
    elif op=="clock":
        results = timing(Path(root),json.loads((a.HERE/"anchor_cost.json").read_bytes()))
    else:
        raise ValueError("search or clock")
    print(json.dumps(results,sort_keys=True,separators=(",",":")))
