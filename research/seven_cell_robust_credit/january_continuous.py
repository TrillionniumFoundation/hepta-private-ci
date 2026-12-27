"""All real two-rule mixtures. One member must have nonnegative aggregate hit margin."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

from january_envelope import rebuild,CONTROLS,interval
from margin_review import OPTIONS
from mix_margin_cpu import HERE,digest
from scale_audit import check


def search(x,y):
    # Each row of x contains savings vs M8 and hit increments, by site.
    check(x.shape[1:]==(13,2) and y.shape==(4,13,2))
    gap = x.sum(1)-y.sum(1).max(0)
    gain,hits = gap.T
    ids = np.flatnonzero(hits>=0)
    check(not np.any((x[:,None,:,0]>y[None,:,:,0]).sum(2).min(1)>=9))
    keep = Counter()
    test_count = 0
    found = []
    candidates = np.arange(len(x))
    for i in ids:
        # Include each unordered pair once. Endpoints are ruled out above.
        if hits[i]==0:
            pool = ids[ids>i]
        else:
            pool = candidates[(hits<0)|(candidates>i)]
        keep["hit"] += len(pool)
        # For a mixture with a negative-hit partner, largest admissible partner
        # weight is h_i/(h_i-h_j). Check gain at both ends of that interval.
        if gain[i]<=0:
            hh = hits[pool]
            pool = pool[np.where(hh>=0,gain[pool]>0,
                                 hits[i]*gain[pool]-hh*gain[i]>0)]
        keep["aggregate"] += len(pool)
        # Each strict site gain needs one positive endpoint. Restrict the other
        # endpoint to the maximal weight allowed by the two aggregate constraints.
        a = x[i,:,0]
        b = x[pool,:,0]
        hi = np.ones(len(pool),np.int64)
        rem = np.zeros(len(pool),np.int64)
        neg = hits[pool]<0
        hi[neg] = hits[i]
        rem[neg] = -hits[pool][neg]
        neg = (gain[pool]<0)&(gain[i]*rem < -gain[pool]*hi)
        hi[neg] = gain[i]
        rem[neg] = -gain[pool][neg]
        check((hi>0).all() and (rem>=0).all())
        live = np.ones(len(pool),bool)
        upper = rem[:,None]*a+hi[:,None]*b
        for panel in y:
            able = (a>panel[:,0])|(upper>(rem+hi)[:,None]*panel[:,0])
            live &= able.sum(1)>=9
        pool = pool[live]
        keep["possible"] += len(pool)
        for j in pool:
            root,count = interval(x[i],x[j],None,None,y,False)
            test_count += count
            if root is not None:
                found.append([int(i),int(j),root])
    witness = None
    if found:
        i,j,w = found[0]
        p = F(w)
        z = (p.denominator-p.numerator)*x[i].astype(object)+p.numerator*x[j].astype(object)
        d = z[None]-p.denominator*y.astype(object)
        totals = d.sum(1)
        wins = (d[:,:,0]>0).sum(1)
        check((totals[:,0]>0).all() and (totals[:,1]>=0).all() and (wins>=9).all())
        witness = dict(indices=[i,j],weight_right=w,per_control=totals.tolist(),unit=p.denominator,
                       wins=wins.tolist(),weights=[OPTIONS[i],OPTIONS[j]])
    return dict(n=len(x),nonnegative=len(ids),counts=keep,probes=test_count,viable=len(found),
                digest=digest(json.dumps(found,separators=(",",":")).encode()),first=witness)


def synthetic():
    rng = np.random.default_rng(261227)
    checked = success = 0
    for _ in range(12):
        y = np.zeros((4,13,2),dtype=np.int64)
        x = rng.integers(-3,8,(20,13,2),dtype=np.int64)
        x[:,:,1] -= 2
        x[:,:6,0] = 0
        for row in x:
            rng.shuffle(row[:,0])
        z = search(x,y)
        count = 0
        for i in range(len(x)):
            for j in range(i,len(x)):
                # Generic sign-cell check without the pruning rules.
                t,_ = interval(x[i],x[j],None,None,y,False)
                checked += 1
                count += int(t is not None)
        check(count==z["viable"])
        success += count
    check(success>0)
    return dict(tested=checked,viable=success)


if __name__=="__main__":
    test = synthetic()
    data,controls = rebuild(*map(Path,sys.argv[1:]))
    old = json.loads((HERE/"january_envelope.json").read_bytes())
    check(old["digest"]==digest(data.astype("<i8").tobytes()))
    check(max(int(np.abs(data).max()),int(np.abs(controls).max()))<=10**6)
    print(json.dumps(dict(synthetic=test,controls=CONTROLS,envelope=search(data,controls),
                          registered=False,extra_examples=0),indent=2,sort_keys=True))
