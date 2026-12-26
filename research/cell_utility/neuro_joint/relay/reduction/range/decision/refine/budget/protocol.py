"""Bound responses before transmission. Missing, late or inconsistent data have no decision."""
from math import ceil,log,sqrt

import numpy as np

from ......model import check,sigmoid
from .....tree import readout
from ...verifier import interval,receive,request_mask
from ..codec import decode,encode,first


ABSTAIN = 2


def packed(mask):
    check(mask.ndim==1 and mask.dtype==np.bool_,"mask")
    return np.packbits(mask,bitorder="little").tobytes()


def selected(raw,n):
    check(len(raw)==(n+7)//8,"bitmap length")
    bits = np.unpackbits(np.frombuffer(raw,np.uint8),bitorder="little")
    check(not bits[n:].any(),"bitmap padding")
    return bits[:n].astype(bool)


def status_frame(outcomes):
    check(outcomes.ndim==1 and np.isin(outcomes,(0,1,ABSTAIN)).all(),"status")
    pairs = (outcomes[:,None].astype(np.int64)>>np.arange(2))&1
    return packed(pairs.astype(bool).ravel())


def status_read(raw,n):
    pair = selected(raw,2*n).reshape(n,2)
    status = pair[:,0].astype(int)+2*pair[:,1]
    check((status<=ABSTAIN).all(),"reserved")
    return status


def reserve(n,cap):
    check(type(n) is int and 0<n<=512 and type(cap) is int and cap>=0,"batch")
    base = 35*n+7*((n+7)//8)+(n+3)//4
    if cap<base:
        return base,-1
    # The second bitmap is rounded up at each sender, even when no
    # full reply will be issued. Never allocate a partial row.
    m = min(n,(cap-base)//35)
    while base+35*m+7*((m+7)//8)>cap:
        m -= 1
    return base,m


def prefix(mask,n):
    check(n>=0,"limit")
    return mask&(mask.cumsum()<=n)


def accepted(total,radius,p):
    lo,hi = interval(total,radius,p)
    return request_mask(lo,hi),lo>.5


def run(values,power,p,cap):
    n = values.shape[1]
    base,limit = reserve(n,cap)
    if limit<0:
        return np.full(n,ABSTAIN),dict(accepted=False,debit=0)
    center,radii,cost = first(values,power)
    total = center[0].copy()
    for t in center[1:]:
        total += t
    unresolved,decision = accepted(total,radii.sum(axis=0),p)
    status = np.where(unresolved,ABSTAIN,decision.astype(int))
    # First request is a full-batch bitmap. The follow-up is indexed
    # only by entries selected in the first request.
    first_request = packed(prefix(unresolved,limit))
    m = int(selected(first_request,n).sum())
    cost += 7*len(first_request)
    escrow = base+35*m+7*((m+7)//8)
    check(escrow<=cap,"first debit")
    mask = selected(first_request,n)
    after = np.zeros(m,bool)
    if m:
        subtotal = center[0,mask].copy()
        remainder = np.zeros((m,1))
        for i in range(1,8):
            positions = selected(first_request,n)
            y,r = center[i,positions],radii[i,positions]
            msg,_ = encode(values[i,positions],y,r,8)
            got,uncertainty = decode(msg,y,r,8)
            subtotal += got
            remainder += uncertainty
            cost += len(msg)
        after,answer = accepted(subtotal,remainder,p)
        status[mask] = np.where(after,ABSTAIN,answer.astype(int))
    exact_limit = (cap-escrow)//280
    second_request = packed(prefix(after,exact_limit))
    cost += 7*len(second_request)
    exact = np.flatnonzero(mask)[selected(second_request,m)]
    check(escrow+280*len(exact)<=cap,"exact debit")
    if len(exact):
        result = values[0,exact].copy()
        for i in range(1,8):
            take = np.flatnonzero(selected(first_request,n))[selected(second_request,m)]
            raw = values[i,take].astype("<f8").tobytes()
            result += receive(raw,len(exact))
            cost += len(raw)
        status[exact] = (sigmoid(readout(result,p)[0])>.5).astype(int)
    wire = status_frame(status)
    cost += len(wire)
    check(cost==escrow+280*len(exact) and cost<=cap,"total debit")
    return status_read(wire,n),dict(accepted=True,debit=cost,first=int(unresolved.sum()),refined=m,
            remaining=int(after.sum()),exact=len(exact),abstain=int((status==ABSTAIN).sum()))


def packet_ceiling(n,m,k):
    """Explicit cost of an uncapped batch for m refinements and k full replies."""
    check(0<=k<=m<=n,"impossible counts")
    return reserve(n,10**9)[0]+35*m+7*((m+7)//8)+280*k


def conditional_cap(n,first_rate,exact_rate,delta):
    """Azuma-Hoeffding with two one-sided allocations. Rates must be justified externally."""
    check(0<=exact_rate<=first_rate<=1 and 0<delta<1,"probabilities")
    slack = sqrt(n*log(2/delta)/2)
    m,k = (min(n,ceil(n*p+slack)) for p in (first_rate,exact_rate))
    return packet_ceiling(n,m,k)
