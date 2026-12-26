"""Search the nested ambiguity sets of the directed fixed-point comparisons."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ..student_teacher_evidence import reachable as r,events

s,check = r.s,r.check
HERE = Path(__file__).parent
N = s.LIMIT
FILES = ("PLAN.md","precision.py","test_precision.py","intervals.py","test_intervals.py","lower.py",
         "../student_teacher_evidence/coverage.json","../student_teacher_evidence/reachable.py",
         "../student_teacher_evidence/scales.py","../student_teacher_evidence/events.py")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def coarse(layer,codes,cap):
    # Reconstruct the entire coarse ambiguity set in bounded slices. Each histogram is visited once.
    i,j = np.triu_indices(cap+1)
    j -= i
    a,b,c,d,last = [layer.down[k] for k in codes]
    pair = a*i+b*j
    order = np.argsort(pair)
    values = pair[order]
    chunks = []
    for k in range(r.negative_cap(layer,cap)+1):
        need = layer.threshold-k*last-c*i-d*j
        hi = np.searchsorted(values,need,side="right")
        lo = np.searchsorted(values,need-cap,side="right")
        size = hi-lo
        if not size.any():
            continue
        row = np.repeat(np.arange(len(i)),size)
        start = np.repeat(lo-np.cumsum(size)+size,size)
        idx = order[start+np.arange(len(row))]
        n = i[row]+j[row]+i[idx]+j[idx]+k
        good = (n<=cap)&(pair[idx]+n>need[row])
        x,y = idx[good],row[good]
        chunks.append(np.column_stack((i[x],j[x],i[y],j[y],np.full(len(x),k,dtype=np.int64))))
    return np.concatenate(chunks) if chunks else np.empty((0,5),dtype=np.int64)


def select(layer,codes,counts):
    score = counts@np.array([layer.down[k] for k in codes],dtype=np.int64)
    return (score<=layer.threshold)&(score+counts.sum(axis=1)>layer.threshold)


def support(layer,codes,cap=N):
    # For a fixed event count, a score collision has difference z with sum(z)=0.
    # The fifth coordinate is determined by the other four.
    a,b,c,d,last = [layer.bias[k] for k in codes]
    delta = tuple(v-last for v in (a,b,c,d))
    check(max(delta)*cap*2<2**63)
    span = np.arange(-cap,cap+1,dtype=np.int64)
    x,y = np.repeat(span,len(span)),np.tile(span,len(span))
    left = x*delta[0]+y*delta[1]
    right = -x*delta[2]-y*delta[3]
    order = np.argsort(left)
    sorted_left = left[order]
    lo = np.searchsorted(sorted_left,right,side="left")
    hi = np.searchsorted(sorted_left,right,side="right")
    seen = 0
    example = None
    for row in np.flatnonzero(hi>lo):
        for col in order[lo[row]:hi[row]]:
            values = list(map(int,(x[col],y[col],x[row],y[row])))
            values.append(-sum(values))
            positive = [max(z,0) for z in values]
            negative = [max(-z,0) for z in values]
            if 0<sum(positive)<=cap:
                seen += 1
                if example is None:
                    shifted = [layer.bias[k] for k in codes]
                    def score(h):
                        return sum(q*w for q,w in zip(h,shifted,strict=True))
                    check(score(positive)==score(negative) and sum(positive)==sum(negative))
                    example = [positive,negative]
    check(seen%2==0)
    return dict(nonzero_differences_up_to_sign=seen//2,example=example)


def minimum(codes,archive):
    start = s.MAIN
    counts = coarse(s.create(start),codes,N)
    check(len(counts)==archive[str(start)]["fallback"] and len(counts)>0)
    check(np.unique(counts,axis=0).shape==counts.shape)
    history = {}
    for p in range(start,55):
        layer = s.create(p)
        reject = select(layer,codes,counts)
        history[str(p)] = int(reject.sum())
        if str(p) in archive:
            check(history[str(p)]==archive[str(p)]["fallback"])
        if not reject.any():
            check(p>start)
            break
        counts = counts[reject]
    else:
        raise ArithmeticError("No resolution in unsigned bound")
    previous = s.create(p-1)
    check(r.enumerate_two(previous,codes,N)[0]==len(counts))
    check(r.enumerate_two(layer,codes,N)[0]==0)
    witness = [0]*7
    for index,n in zip(codes,counts[0],strict=True):
        witness[index] = int(n)
    def classification(use):
        score = sum(v*w for v,w in zip(use.bias,witness,strict=True))
        return use.classify(score,sum(witness))
    check(classification(previous)==s.RECHECK and classification(layer)==int(layer.exact(witness)))
    return dict(minimum=p,history=history,witness=witness,exact=layer.exact(witness),
                collision=support(layer,codes),score_bits=(max(layer.bias)*N).bit_length(),
                values=layer.profile())
