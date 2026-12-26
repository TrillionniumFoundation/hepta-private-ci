"""Use only received gradient frames and exact differences of two shared iterates."""
from math import sqrt

import numpy as np

from ..direct_line.wire import enclosure
from ..direct_pcg.certificate import D,M,lift
from ..direct_secant.observe import estimate
from ..direct_shards.wire import N
from ..model import check


PRIMARY = "anchor_delta"
METHODS = ("secant",PRIMARY,"last_delta","flipped")


def displacement(x,previous):
    return [lift(a,D)-lift(b,D) for a,b in zip(x,previous,strict=True)]


def secant(s,first,last):
    old,ra = enclosure(first,8)
    new,rb = enclosure(last,8)
    c = [x-y for x,y in zip(new,old,strict=True)]
    r = [x+y for x,y in zip(ra,rb,strict=True)]
    dot = sum(t*y for t,y in zip(s,c,strict=True))
    radius = sum(abs(t)*b for t,b in zip(s,r,strict=True))
    return c,r,dot,radius


def normalized(estimate,diagonal,flip,seq,node):
    c,r,dot,radius = estimate
    if dot<=radius:
        return np.zeros(N),0
    normalizer = sqrt(dot/(D*M))
    raw = np.asarray([x/M for x in c])/normalizer
    check(np.isfinite(raw).all(),"finite")
    cap = np.sqrt(diagonal)
    w = np.clip(raw,-cap,cap)
    count = int(np.count_nonzero(raw!=w))
    if flip:
        rng = np.random.default_rng(724931+8*seq+node)
        w *= rng.choice((-1.,1.),size=N)
    return w,count


def reference(name,replay):
    check(name in METHODS,"method")
    if name=="secant" or not replay:
        return None
    return replay[-1] if name=="last_delta" else replay[0]


def metric(base,decoded,x,packets,seq,name,prior):
    if prior is None:
        check(seq==1 or name=="secant","missing reference")
        terms = np.stack([estimate(o,x,g,i,seq,"secant")[0]
                          for i,(o,g) in enumerate(zip(decoded,packets,strict=True),1)])
    else:
        idx,prev,received = prior
        check(idx==(seq-1 if name=="last_delta" else 1) and idx<seq,"reference age")
        diff = displacement(x,prev)
        terms = np.stack([normalized(secant(diff,g,h),owner.diagonal,name=="flipped",seq,i)[0]
                          for i,(owner,g,h) in enumerate(zip(decoded,received,packets,strict=True),1)])
    result = terms.T@terms
    result.flat[::N+1] = 0.
    result *= .5
    result += base
    check(np.array_equal(np.diag(result),np.diag(base)),"same diagonal")
    return result
