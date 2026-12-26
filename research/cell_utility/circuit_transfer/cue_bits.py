"""Training-sketch and one-bit peer decisions with the full local confirmation test."""
from fractions import Fraction as F
import json

import numpy as np

import cue as c


def training(z):
    groups,views = c.topology(z)
    rng = c.chooser(20261226300+z)
    check_groups = rng.permutation(np.repeat(np.arange(4),4))
    c.check(np.array_equal(groups,check_groups),"groups")
    ids = np.arange(16)
    for i in range(16):
        random = rng.choice(ids[ids!=i],3,replace=False)
        c.check(random.tolist()==views["random"][i],"random")
    events = rng.random((48,4))<.25
    pairs = []
    for key,drop in enumerate((.84,.60)):
        r = c.chooser(20261226320+2*z+key)
        n = r.binomial(1024,c.public()[0],size=(48,16))
        x = r.binomial(n,np.where(events[:,groups],drop,float(c.d.P)))
        c.check(c.affinity(n,x)==views[("weak","strong")[key]],"affinity")
        pairs.append((n,x))
    return groups,views,pairs


def adjacency(n,x):
    v = 4096*x-3624*n
    bits = (v*48>v.sum(axis=0)).astype(np.int64)
    residual = bits*48-bits.sum(axis=0)
    gram = residual.T@residual
    def score(i,j):
        a = int(gram[i,j])
        den = int(gram[i,i])*int(gram[j,j])
        return (-F(abs(a)*a,den) if den else F()),j
    return [sorted((j for j in range(16) if j!=i),key=lambda j:score(i,j))[:3] for i in range(16)]


def monitor(local,peer,delay=0):
    # Peer bit counts are uncalibrated suggestions only.
    pre,values,minimum = c.cumulative(peer)
    at = c.first(values>=5)
    pos = (np.minimum(at,c.H)-1)[...,None]
    ref = np.take_along_axis(minimum,pos,axis=-1)
    earliest = (pre[...,:-1]==ref).argmax(axis=-1)
    c.check(np.all(earliest<at),"future score")
    lp,ls,_ = c.cumulative(local)
    base = np.take_along_axis(lp,earliest[...,None],axis=-1)
    confirmed = (lp[...,1:]-base>=c.CONFIRM)&(np.arange(1,c.H+1)>=(at+delay)[...,None])
    return c.first(confirmed|(ls>=c.HALF))


def fold(z):
    groups,views,pairs = training(z)
    links = {key:adjacency(*p) for key,p in zip(("weak","strong"),pairs)}
    out = {}
    for case in c.CASES:
        n,x,bad,period = c.deployment(z,groups,case)
        local = c.increments(n,x)
        bits = np.where(local>0,1,-1)
        row = {"local":c.first(c.cumulative(local)[1]>=c.TARGET)}
        for name,graph in views.items():
            row[name+"-exact-link"] = monitor(local,c.peer_sum(bits,graph))
        for name,graph in links.items():
            peer = c.peer_sum(bits,graph)
            row[name+"-both"] = monitor(local,peer)
            row[name+"-late"] = monitor(local,peer,1)
            row[name+"-drop"] = monitor(local,c.peer_sum(bits,[g[:2] for g in graph]))
            row[name+"-history"] = c.monitor(local,c.peer_sum(local,graph))[1]
        out[case] = {key:c.outcome(t,bad,period) for key,t in row.items()}
    return dict(graphs=links,same={k:sum(int(groups[i]==groups[j]) for i,g in enumerate(v) for j in g)
                                 for k,v in links.items()},cases=out)


def report(tests):
    means = {}
    for name,count in zip(c.CASES,(0,16,4,1,4,4)):
        rows = [v["cases"][name] for v in tests]
        means[name] = {k:c.rate([sum(col) for col in zip(*(r[k] for r in rows))],count,len(rows))
                       for k in rows[0]}
    wins = {}
    for method in ("local","random-exact-link","dense-exact-link"):
        vals = [v["cases"]["group"] for v in tests]
        wins[method] = [c.rate(v["strong-both"],4)["gain"]-c.rate(v[method],4)["gain"] for v in vals]
    return dict(summary=means,deltas=wins,passed=all(min(v)>0 for v in wins.values()))


def run():
    tests = [fold(z) for z in range(8)]
    return dict(tests=tests,production=False,**report(tests))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
