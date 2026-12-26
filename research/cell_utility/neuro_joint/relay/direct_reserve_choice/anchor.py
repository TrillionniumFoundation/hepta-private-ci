"""Training-only choice rules and sensitivity to resampling complete tasks."""
from collections import Counter
from fractions import Fraction as F
import numpy as np
from prefix import DOMAINS,root
from ..direct_repeated.study import IDS,bit,check,ranking,prior,serialize,TEACHERS


def policies(fitted):
    a,b = (fitted[d] for d in DOMAINS)
    u,v = a["rate"],b["rate"]
    m,n = a["rows"],b["rows"]
    criteria = {
        "average":[(x+y)/2 for x,y in zip(u,v,strict=True)],
        "pooled":[(m*x+n*y)/(m+n) for x,y in zip(u,v,strict=True)],
        "worst":[min(x,y) for x,y in zip(u,v,strict=True)],
        "regret":[-max(max(u)-x,max(v)-y) for x,y in zip(u,v,strict=True)]}
    pick = {k:ranking(vals)[0] for k,vals in criteria.items()}
    return pick,criteria


def mixtures(fitted):
    a,b = [fitted[d]["rate"] for d in DOMAINS]
    # Exact breakpoints for every pair, including nonwinning intersections.
    points = {F(0),F(1)}
    for i in IDS:
        for j in IDS:
            dx = a[i]-a[j]-b[i]+b[j]
            if dx and 0<(w:=(b[j]-b[i])/dx)<1:
                points.add(w)
    def rank(w):
        return ranking([w*a[i]+(1-w)*b[i] for i in IDS])
    pts = sorted(points)
    return dict(at=[(p,rank(p)) for p in pts],
                between=[(p,q,rank((p+q)/2)) for p,q in zip(pts,pts[1:])])


def matrix(rows):
    return np.array([[sum(bit(ep) for ep in rows[k][i]) for i in IDS] for k in sorted(rows)],dtype=np.int64)


def resample(train,rng):
    x,y = (matrix(train[d]) for d in DOMAINS)
    # Use cross products so ties remain exact when both task counts differ.
    def sample(table):
        n = len(table)
        return table[rng.integers(n,size=(20000,n))].sum(axis=1)
    rates = np.minimum(sample(x)*len(y),sample(y)*len(x))
    return np.bincount(rates.argmax(axis=1),minlength=3).tolist()


def sensitivity(train,expected):
    fit = {d:prior(train[d]) for d in DOMAINS}
    check(serialize(fit)==expected,"training rates")
    pick,criteria = policies(fit)
    drop = {}
    halves = []
    for d in DOMAINS:
        counts = Counter()
        for k in train[d]:
            rows = {j:v for j,v in train[d].items() if k!=j}
            counts[policies(fit|{d:prior(rows)})[0]["worst"]] += 1
        drop[d] = [counts[i] for i in IDS]
    for parity in (0,1):
        parts = [{d:{k:train[d][k] for k in sorted(train[d])[p::2]} for d in DOMAINS}
                 for p in (parity,1-parity)]
        check(all(set(parts[0][d]).isdisjoint(parts[1][d]) for d in DOMAINS),"half split")
        fit_half = {d:prior(parts[0][d]) for d in DOMAINS}
        chosen,values = policies(fit_half)
        test = {}
        for d in DOMAINS:
            table = prior(parts[1][d])
            raw = table["successes"]
            test[d] = dict(rows=table["rows"],all_fixed=raw,training_leader=raw[fit_half[d]["order"][0]],
                           worst=raw[chosen["worst"]])
        halves.append(dict(train=fit_half,selected=chosen,criteria=values,other_half=test))
    return fit,dict(teachers=TEACHERS,criteria=criteria,selected=pick,leave_one=drop,halves=halves,
                    bootstrap=resample(train,np.random.default_rng(91307)),mixtures=mixtures(fit))
