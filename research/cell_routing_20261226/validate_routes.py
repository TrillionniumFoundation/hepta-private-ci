"""Offline family-wide sampling contract for four specified, deterministic finite domains."""
from fractions import Fraction
from math import comb

import numpy as np

from prefix import require

SIZE = 65536
BAD = SIZE//20+1
RISK = Fraction(1,20*384)


def miss(k,bad=BAD):
    require(type(k) is int and type(bad) is int and 0<=k<=SIZE and 0<=bad<=SIZE,"counts")
    return Fraction(comb(SIZE-bad,k),comb(SIZE,k))


def budget():
    n = 1
    while miss(n)>RISK:
        n += 1
    require(miss(n)<=RISK<miss(n-1),"integer threshold")
    return n


def code(x):
    require(x.ndim==2 and x.shape[1]==8 and x.dtype.kind in "iu"
            and ((x>=0)&(x<=3)).all(),"input")
    return (x.astype(np.int64) @ (4**np.arange(8))).astype("<u2")


def cube():
    rows = np.arange(SIZE)
    return ((rows[:,None]>>(np.arange(8)*2))&3).astype(np.uint8)


def targets(world,c,x):
    """Generate alternatives after the learner and test budget have been fixed."""
    base = world.response(c)(x)
    if world.arity[c]==2:
        return [base]*4
    order = world.locations[c]
    ignored = sorted(set(range(8))-set(order))
    special = (x[:,order]!=0).all(axis=1)
    one = special & (x[:,ignored[0]]==3)
    two = one & (x[:,ignored[1]]==3)
    return [base,*((base+mask)%4 for mask in (special,one,two))]


def sample(m,world,c,x,pred,n):
    axes = m["ids"]
    variants = np.zeros((4**len(axes),8),int)
    variants[:,axes] = np.indices((4,)*len(axes)).reshape(len(axes),-1).T
    historical = code(m["x"])
    declared = code(variants)
    results = []
    for condition,truth in enumerate(targets(world,c,x)):
        g = np.random.default_rng(np.random.SeedSequence([83420261226,world.j,c,condition]))
        draws = g.choice(SIZE,size=n,replace=False)
        require(len(np.unique(draws))==n,"repeat")
        # Test the fixed indices. The full count is only a diagnostic audit.
        previous = int(np.sum(pred[historical]!=truth[historical]))
        restricted = int(np.sum(pred[declared]!=truth[declared]))
        bad = np.flatnonzero(pred[draws]!=truth[draws])
        spent = int(bad[0])+1 if len(bad) else n
        mismatch = int(np.sum(pred!=truth))
        results.append([mismatch,previous,restricted,int(len(bad)>0),spent])
    return results


def report(rows,n):
    a = np.array(rows)
    require(a.shape==(96,4,5),"coverage")
    records = []
    for j in range(4):
        error,replay,support,flag,cost = a[:,j].T
        outside = error>=BAD
        records.append(dict(exceeding=int(outside.sum()),all_misses=int(error.sum()),
            replay_rejections=int((replay>0).sum()), support_rejections=int((support>0).sum()),
            sample_rejections=int(flag.sum()), passed_over_limit=int(np.sum(outside & (flag==0))),
            rejected_below_limit=int(np.sum((~outside) & (flag==1))), sample_cost=int(cost.sum())))
    return {"family":384,"size":SIZE,"bad":BAD,"per_test":str(RISK),"budget":n,
            "miss_previous":float(miss(n-1)),"miss_bound":float(miss(n)),
            "summaries":records,"rows":rows}
