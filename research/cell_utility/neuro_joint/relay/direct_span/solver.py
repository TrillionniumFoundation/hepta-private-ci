"""Owner statistics for one projected ridge fit and one independent acceptance check."""
from time import perf_counter_ns

import numpy as np
from scipy.linalg import solve as symmetric_solve

from ..direct_line.dyadic import U,prepare,product,ridge,upward
from ..direct_line.solver import initial
from ..direct_line.wire import BOUND,Ledger
from ..direct_pcg.certificate import lift
from ..model import check
from .basis import basis
from .wire import COEFF,DECISION,STATS,UPPER,cost,pack,unpack


def projected(rows,anchors,name,d,link):
    dictionaries = []
    g = np.zeros((d+1,d+1))
    h = np.zeros(d+1)
    for node,(a,y) in enumerate(rows):
        t,rank = basis(anchors[node],name,d)
        if node:
            check(t.tobytes()==dictionaries[0].tobytes(),"shared basis")
        dictionaries.append(t)
        z = a@t
        m,r = z.T@z,z.T@y
        if node:
            data = link.transfer(STATS,node,pack(m,r))
            decoded,b = unpack(data,d)
            check(np.array_equal(decoded[:,-1],m[:,-1]) and b[-1]==r[-1],"anchor moments")
            if name in ("history","random"):
                check(np.array_equal(decoded[:d,:d],m[:d,:d]) and np.array_equal(b,r),"integer counts")
            m,r = decoded,b
        g += m
        h += r
    return dictionaries,rank,g,h


def small(g,h,t,rank):
    beta = np.zeros(len(h))
    if not rank:
        return beta,0,0.
    m = g[:rank,:rank]
    eig,rotation = np.linalg.eigh(m)
    minimum = float(eig[0])
    repairs = int(np.sum(eig<0.))
    if repairs:
        m = (rotation*np.maximum(0.,eig))@rotation.T
    u = t[:,:rank]
    beta[:rank] = symmetric_solve(m+4.*(u.T@u),h[:rank],assume_a="pos")
    check(np.isfinite(beta).all(),"solve")
    return beta,repairs,minimum


def proposal(ts,weights,link):
    raw = weights.astype("<f4").tobytes()
    candidates = []
    for node,t in enumerate(ts):
        msg = link.transfer(COEFF,node,raw) if node else raw
        co = np.frombuffer(msg,"<f4").astype(float)
        x = (t@co).astype("<f4")
        check(np.isfinite(x).all(),"projected coefficients")
        candidates.append(x)
    check(all(v.tobytes()==candidates[0].tobytes() for v in candidates),"identical candidate")
    return candidates


def validate(integer,anchors,x,link):
    change = true = ridge(x[0],x[0])-ridge(anchors[0],anchors[0])
    for i,rows in enumerate(integer):
        before = rows.residual(anchors[i])
        after = rows.residual(x[i])
        diff = product(after,after)-product(before,before)
        true += diff
        if i:
            payload = BOUND.pack(upward(diff))
            value, = BOUND.unpack(link.transfer(UPPER,i,payload))
            diff = lift(value,U)
        change += diff
    check(true<=change,"loss change bound")
    accepted = change<0
    for i in range(8):
        commit = link.transfer(DECISION,i,bytes([accepted]))[0] if i else accepted
        if commit:
            anchors[i] = x[i]
    check(all(q.tobytes()==anchors[0].tobytes() for q in anchors),"decision")
    return dict(accepted=accepted,upper_delta=upward(change),actual_delta=true/U)


def audit(rows,t,rank,center,anchor,weights,candidate,final,record):
    def energy(delta):
        return float(4.*(delta@delta)+sum(np.sum((a@delta)**2) for a,_ in rows))

    oracle = np.zeros_like(center)
    if rank:
        a,y = (np.concatenate(parts) for parts in zip(*rows,strict=True))
        u = t[:,:rank]
        z = a@u
        co = symmetric_solve(z.T@z+4.*(u.T@u),z.T@y,assume_a="pos")
        oracle = u@co
    transmitted = t@weights
    projected_gap = energy(oracle-center)
    raw_gap = energy(transmitted-center)
    transport = energy(transmitted-oracle)
    check(abs(raw_gap-projected_gap-transport)<1e-8,"Galerkin identity")
    original = energy(anchor.astype(float)-center)
    proposed = energy(candidate.astype(float)-center)
    gap = energy(final.astype(float)-center)
    check(abs(proposed-original-record["actual_delta"])<1e-8 and gap<=original+1e-9,"objective")
    return dict(anchor_gap=original,subspace_gap=projected_gap,transport_gap=transport,
                rounding_gap=proposed-raw_gap,proposed_gap=proposed,gap=gap,
                distance=float(np.linalg.norm(final.astype(float)-center)),
                projection_distance=float(np.linalg.norm(final.astype(float)-oracle)))


def solve(rows,cap,center,expected,name,d):
    bill = cost(d)
    if bill>cap:
        return None,dict(required=bill,failed=True),{}
    t0 = perf_counter_ns()
    link = Ledger(dict(cap=cap,rounds=0,setup=bill,step=0))
    anchors,_ = initial(rows,link,8,False)
    anchor = anchors[0].copy()
    check(anchor.tobytes()==expected.tobytes(),"common anchor")
    t1 = perf_counter_ns()
    dictionaries,rank,g,h = projected(rows,anchors,name,d,link)
    t2 = perf_counter_ns()
    weights,repairs,minimum = small(g,h,dictionaries[0],rank)
    t3 = perf_counter_ns()
    candidates = proposal(dictionaries,weights,link)
    t4 = perf_counter_ns()
    integer = [prepare(a,y) for a,y in rows]
    t5 = perf_counter_ns()
    record = validate(integer,anchors,candidates,link)
    receipt = link.receipt(0)
    t6 = perf_counter_ns()
    extra = audit(rows,dictionaries[0],rank,center,anchor,weights,candidates[0],anchors[0],record)
    t7 = perf_counter_ns()
    log = dict(initial=t1-t0,moments=t2-t1,solve=t3-t2,proposal=t4-t3,integer=t5-t4,
               validation=t6-t5,audit=t7-t6,total=t6-t0)
    row = dict(**record,**extra,**receipt,failed=False,rank=rank,repairs=repairs,
               minimum=minimum,basis_bytes=sum(t.nbytes for t in dictionaries))
    return anchors[0],row,log
