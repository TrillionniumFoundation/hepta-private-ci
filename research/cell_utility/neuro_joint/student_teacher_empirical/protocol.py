"""Label-free route learners. The peer prior is frozen before the continuation of the evidence tape."""
import numpy as np

from . import prior

m,r,x,check = prior.m,prior.m.r,prior.m.x,prior.check
P,B,N,K = m.P,m.B,m.N,m.K
ACTORS = ("random_15","sorted_15","pooled_47")
STATIC = r.FIXED+(r.LOCAL,r.STEP)+ACTORS
MIX = prior.FAMILY+("known_protected",)
ALL = STATIC+MIX
MAIN = "main"
PRIMARY = ("fixed_244",r.STEP,"known","sorted_15")


def others(indices,permutation):
    check(sorted(permutation)==list(range(P)))
    frames = [r.packet(z) for z in indices[:,:B]]
    values = np.asarray([r.restore(v) for v in frames],dtype=np.int64)
    local = values@x.weights()[x.FIX]
    by_signal = sorted(range(P),key=lambda j:(int(local[j]),j))
    peers = {}
    for name,order,width in zip(ACTORS,(permutation,by_signal,range(P)),(16,16,48),strict=True):
        extra = np.zeros_like(values)
        for ids in np.asarray(order,dtype=np.int64).reshape(-1,width):
            extra[ids] = values[ids].sum(axis=0)-values[ids]
        check((extra.sum(axis=1)==B*(width-1)).all())
        peers[name] = extra
    return peers


def controls(indices,permutation):
    peers = others(indices,permutation)
    prior_counts = np.array(x.PRIOR,dtype=np.int64)
    h = np.eye(5,dtype=np.int64)[indices]
    before = h.cumsum(axis=1)-h
    for k,label in enumerate(r.FIXED):
        yield label,np.full_like(indices,k)
    yield r.LOCAL,np.repeat(r.arms(prior_counts,before[:,::B],None),B,axis=1)
    yield r.STEP,r.arms(prior_counts,before,None)
    for label,extra in peers.items():
        selected = r.arms(prior_counts,before[:,B::B],extra)
        start = np.full((P,1),x.FIX,dtype=np.int64)
        yield label,np.repeat(np.concatenate((start,selected),axis=1),B,axis=1)


def simulate(raw,permutation):
    indices = r.project(raw)
    learned,gates,priors = prior.policies(indices[:,:B])
    check(((learned["known"]%2)==0).all())
    learned["known_protected"] = learned["known"]//2+np.array(prior.FIXED,dtype=np.int64)
    tape = m.tabulate(m.reference_tape(indices))
    records = {}
    for name,chosen in controls(indices,permutation):
        stops,scores = r.decisions(indices,chosen)
        records[name] = dict(first=stops.tolist(),model=x.digest(chosen.astype(np.uint8).tobytes()),
                             scores=x.digest(scores.astype("<i8").tobytes()))
    for name,weights in learned.items():
        stops,scores = m.decisions(tape,weights)
        check((stops[stops>0]>B).all())
        if name in ("main","reject"):
            stay = ~np.array(gates)
            anchor = np.array(records["fixed_244"]["first"])
            check((stops[stay]==anchor[stay]).all())
        records[name] = dict(first=stops.tolist(),model=x.digest(weights.astype("<u4").tobytes()),
                             scores=x.digest(scores.astype("<i8").tobytes()))
    check(tuple(records)==ALL)
    return dict(records=records,gate=gates,input=x.digest(raw),priors=x.digest(priors.astype("<u4").tobytes()),
                packets=P*(P-1),payload=P*(P-1)*r.BYTES)
