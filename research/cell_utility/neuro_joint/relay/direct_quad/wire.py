from fractions import Fraction as F
from statistics import median
from time import perf_counter_ns

import numpy as np

from ..direct_moments.replay import tick,delta
from ..direct_shards.wire import frame,body
from ..model import check
from .states import BODY,NATIVE,Q,decode,encoded,probabilities,reference,states,summarize,unpack


UP,TASK,DOWN,ACK = range(175,179)


def local(x,y,ids,key,regime,kernel):
    check(0<len(x)==len(y)==len(ids)<=128 and np.isin(y,(0,1)).all(),"endpoint rows")
    groups,counts = np.unique(ids,return_counts=True)
    check(len(groups)<=4 and max(counts)<=32,"support split")
    bits = states(x,key)
    labels = y.astype("u1")
    masks = [ids==k for k in groups] if regime=="task" else [slice(None)]
    records = []
    elapsed = 0
    for mask in masks:
        a,b = bits[mask].tobytes(),labels[mask].tobytes()
        start = perf_counter_ns()
        raw = kernel(a,b)
        elapsed += perf_counter_ns()-start
        records.append(BODY.unpack(raw))
        check(sum(records[-1])==len(a),"event count")
    totals = summarize(records,regime)
    n = len(groups) if regime=="task" else len(y)
    if regime=="task":
        raw = BODY.pack(*(round(v*Q/n) for v in totals))
    return totals,n,raw,np.sum(records,axis=0).tolist(),elapsed


def exchange(blocks,key,regime,shrink,kernel):
    start = tick()
    check(len(blocks)==8,"endpoints")
    truth,actual,models,counts = [],[],[],[]
    upload = down = receipts = elapsed = remote = calls = 0
    op = UP if regime=="event" else TASK
    for owner,block in enumerate(blocks):
        values,n,raw,info,time = local(*block,key,regime,kernel)
        models.append(unpack(encoded(values,shrink)))
        truth.append(values)
        counts.append(info)
        elapsed += time
        calls += n if regime=="task" else 1
        if owner:
            upload += len(msg:=frame(op,owner,n,raw,bits=8,seq=1))
            values = decode(body(msg,op,owner,n,bits=8,seq=1),regime,n)
            remote += n
        actual.append(values)
    merge = lambda rows:[sum(t) for t in zip(*rows,strict=True)]
    deployed = merge(actual)
    payload = encoded(deployed,shrink)
    chosen = unpack(payload)
    for i in range(1,8):
        down += len(msg:=frame(DOWN,i,1,payload,bits=16,seq=1))
        check(unpack(body(msg,DOWN,i,1,bits=16,seq=1))==chosen,"table")
        receipts += len(echo:=frame(ACK,i,1,bytes([DOWN]),seq=1))
        check(body(echo,ACK,i,1,seq=1)==bytes([DOWN]),"ack")
    end = tick()
    error = F(remote,2*Q) if regime=="task" else F(0)
    ideal = merge(truth)
    check(all(abs(x-y)<=error and bool(x)==bool(y) for x,y in zip(deployed,ideal,strict=True)),"mass")
    exact,_ = probabilities(ideal,shrink)
    _,radii = probabilities(deployed,shrink,error)
    check(all(abs(a-b)<=r for a,b,r in zip(chosen,exact,radii,strict=True)),"probability bound")
    info = dict(ledger=dict(upload=upload,returned=down,ack=receipts),calls=calls,
                support=counts,absent=[not sum(ideal[j:j+2]) for j in range(0,8,2)],
                tables=[list(map(float,m)) for m in models],shared=list(map(float,chosen)),
                exact=list(map(float,exact)),radii=list(map(float,radii)))
    return (info,chosen,exact,radii),[*delta(start,end),elapsed,*delta(end,tick())]


def paired(blocks,key,regime,shrink,kernels,index):
    procedures = dict(kernels,python=reference)
    records = {k:[] for k in NATIVE}
    first = None
    for r in range(4):
        for i in range(3):
            name = NATIVE[(i+index+r)%3]
            result,timing = exchange(blocks,key,regime,shrink,procedures[name])
            if first is None:
                first = result
            check(result==first,"same messages, rates and bounds")
            if r:
                records[name].append(timing)
    clocks = {k:[median(t) for t in zip(*values,strict=True)] for k,values in records.items()}
    return first,clocks
