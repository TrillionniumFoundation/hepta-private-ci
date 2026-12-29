"""Deliberately difficult *synthetic* cases located with the cosine path alone."""
import json
from tempfile import TemporaryDirectory
import sys
import numpy as np
from benchmark import SIZES, Native, STEM, HERE, Structured, Stem, F, Q, check, compare, run, digest


def find(m,op):
    x = np.random.default_rng(771).uniform(-.125,.125,(12,8,32)).astype(F)
    x[:,:,16:20] = (x[:,:,16:20]>0).astype(F)
    theta = np.repeat([.5,(5*Q//6+1)/Q],6)
    def target(values):
        x[:,:,0] = values[:,None]
        return run(m,x,op)[2][:,-1,2,0].astype("d")
    low = -np.ones(len(x),F)
    high = np.ones(len(x),F)
    active = (target(low)<theta)&(target(high)>=theta)
    check(active[:6].any(),"no legal interval")
    # Bracketing only. Each constructed input is replayed from the released initial state.
    for _ in range(23):
        mid = ((low+high)*F(.5)).astype(F)
        below = target(mid)<theta
        low = np.where(below,mid,low)
        high = np.where(below,high,mid)
    pair = np.concatenate((x.copy(),x.copy()))
    pair[:,:,0] = np.r_[low,high][:,None]
    return pair,np.tile(active,2),np.tile(theta,2)


def run_edges(size,op):
    src = STEM/"results"/size/"weights.npz"
    fast = Structured(src,"cos")
    x,active,theta = find(fast,op)
    baseline = run(Stem.load(src),x,op)
    p = baseline[2][:,-1,2,0].astype("d")
    modes = {}
    for name,m in (("cos",fast),("table",Structured(src,"table"))):
        after = run(m,x,op)
        q = after[2][:,-1,2,0].astype("d")
        detail = []
        for cut in (.5,(5*Q//6+1)/Q):
            use = active&(theta==cut)
            changed = ((p<cut)!=(q<cut))&use
            hit = np.flatnonzero(changed)
            item = dict(cut=cut,bracketed=int(use.sum()),flips=int(len(hit)))
            if len(hit):
                i = int(hit[0])
                item.update(example=dict(index=i,dense=float(p[i]),candidate=float(q[i]),
                                         value=float(x[i,0,0]),tick=7))
            detail.append(item)
        modes[name] = dict(last=detail,all_positions=compare(x,baseline,after))
    return dict(size=size,inputs=digest(x),shape=list(x.shape),modes=modes)


if __name__=="__main__":
    with TemporaryDirectory(dir=HERE) as tmp:
        op = Native(tmp)
        results = []
        for size in SIZES:
            record = run_edges(size,op)
            results.append(record)
            print(size,[record["modes"][n]["last"] for n in ("cos","table")],file=sys.stderr,flush=True)
    print(json.dumps(results,indent=2,sort_keys=True,allow_nan=False))
