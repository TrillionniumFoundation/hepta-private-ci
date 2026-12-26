"""Peer-only estimation of a prevalence prior. No device labels, neighborhood names or task feedback."""
import json

import numpy as np

from . import mixture as m

x,check,P = m.x,m.check,m.P
RANGE = tuple(range(96))
BASE = tuple(24 if k<8 else 8 if k<32 else 3 for k in RANGE)
ASSIGN = tuple(min(range(m.K),key=lambda j:abs(x.RATES[j]-(256-k))) for k in RANGE)
RATIO = 1<<20
ITERATIONS = 12
NO_GATE = ("uniform","known","learned","protected")
CONDITIONAL = ("reject","local","main")
FAMILY = NO_GATE+CONDITIONAL
FIXED = tuple(m.HALF*int(j==m.ANCHOR) for j in range(m.K))


def relative(h):
    # Common denominators cancel. The color-only symbol contributes k/256.
    check(len(h)==5 and all(type(v)==int and v>=0 for v in h) and sum(h)==m.B)
    return tuple((256-k)**h[0]*(4096-15*k)**h[1]*(2048-7*k)**h[2]*(1024-3*k)**h[3]*k**h[4]
                 for k in RANGE)


def quantize(row):
    top = max(row)
    check(top>0)
    return [max(1,y*RATIO//top) if y else 0 for y in row]


def apportion(values,units):
    mass = sum(values)
    check(mass>0 and all(v>=0 for v in values))
    pairs = [divmod(v*units,mass) for v in values]
    out = [a for a,b in pairs]
    extra = units-sum(out)
    for j in sorted(range(len(values)),key=lambda k:-pairs[k][1])[:extra]:
        out[j] += 1
    check(sum(out)==units)
    return tuple(out)


def fit(likelihood):
    # Diagonal evidence is removed each iteration, so each row is fitted to 47 other positions.
    check(likelihood.shape==(P,len(RANGE)) and likelihood.dtype==np.int64)
    check(likelihood.min()>=0 and likelihood.max()<=RATIO and (likelihood.sum(axis=1)>0).all())
    smooth = np.asarray(apportion(BASE,m.WEIGHT),dtype=np.int64)
    weights = smooth[None,:].repeat(P,axis=0)
    check(m.WEIGHT**2*RATIO<2**63 and P*m.WEIGHT**2<2**63)
    ids = np.arange(P)
    for _ in range(ITERATIONS):
        weighted = weights[:,None,:]*likelihood[None,:,:]
        assigned = weighted*m.WEIGHT//weighted.sum(axis=2,keepdims=True)
        assigned[ids,ids,:] = 0
        total = smooth+assigned.sum(axis=1)
        weights = total*m.WEIGHT//total.sum(axis=1,keepdims=True)
        check((weights>0).all())
    return weights


def posterior(raw,distribution):
    masses = [0]*m.K
    for v,w,j in zip(raw,distribution,ASSIGN,strict=True):
        masses[j] += v*int(w)
    return apportion(masses,m.HALF),sum(masses)


def policies(prefix):
    check(prefix.shape==(P,m.B))
    frames = [m.r.packet(row) for row in prefix]
    parsed = [m.r.restore(blob) for blob in frames]
    terms = [relative(h) for h in parsed]
    prior = fit(np.asarray([quantize(t) for t in terms],dtype=np.int64))
    output = {k:[] for k in FAMILY}
    accepts = []
    constant = apportion([1]*m.K,m.HALF)
    def twice(v):
        return tuple(2*j for j in v)
    def protect(v):
        return tuple(i+j for i,j in zip(v,FIXED,strict=True))
    for row,weights in zip(terms,prior,strict=True):
        local,z0 = posterior(row,BASE)
        peer,z1 = posterior(row,weights)
        allow = z1*sum(BASE)>z0*int(weights.sum())
        accepts.append(allow)
        output["uniform"].append(twice(constant))
        output["known"].append(twice(local))
        output["learned"].append(twice(peer))
        output["protected"].append(protect(peer))
        output["reject"].append(twice(peer if allow else FIXED))
        output["local"].append(twice(peer if allow else local))
        output["main"].append(protect(peer if allow else FIXED))
    return {key:np.asarray(vals,dtype=np.int64) for key,vals in output.items()},accepts,prior


def audit():
    files = m.identity()
    check(sum(BASE)==576 and [sum(BASE[a:b]) for a,b in m.t.INTERVALS]==[192]*3)
    check(m.WEIGHT**2*RATIO<2**63)
    return dict(files=files,known=BASE,arms=ASSIGN,iterations=ITERATIONS,ratio_scale=RATIO,
                smoothing=apportion(BASE,m.WEIGHT),evidence=m.table_audit())


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
