"""Combine only current model objects. No task names, targets or time indices enter these rules."""
from fractions import Fraction
from hashlib import sha256

import numpy as np

from ..student_teacher_gramspace import verify as g

s,c,check,Q=g.s,g.c,g.check,g.Q
N=s.w.N
MARKS=(0,72,144,216,432)
KINDS=("equal","slots")
COLUMNS=("versions","changed","coordinates","l1","linf","residual_l1","residual_linf")


def indistinguishable():
    # Six slots per worker. Fill unused rows with x=y=0.
    cases=[]
    for ga,ba in ((1,1),(6,2)):
        gb,bb=1,0
        local=Fraction(ba,ga+4),Fraction(bb,gb+4)
        common=Fraction(ba+bb,ga+gb+4)
        cases.append((local,common))
    check(cases[0][0]==cases[1][0] and cases[0][1]!=cases[1][1])
    return [[str(a),str(b),str(t)] for (a,b),t in cases]


def actions(features,weights):
    check(features.ndim==3 and features.shape[1:]==(7,N) and weights.ndim==2 and weights.shape[1]==N)
    check(features.dtype==weights.dtype==np.dtype("<i8"))
    check(0<=features.min() and features.max()<=4 and weights.min()>=-576*Q and weights.max()<=576*Q)
    check(4*N*576*Q<2**63)
    # Pure batching of independent dot products. No statistics or normalization over the batch.
    values=(features.reshape(-1,N)@weights.T).T
    return values.reshape(len(weights),len(features),7).argmax(axis=2).astype("u1")


def hasharray(a):
    return sha256(a.tobytes(order="C")).hexdigest()


def combine(private,heads,counts):
    k=len(private)
    check(private.shape==(k,s.w.SIZE) and heads.shape==(k,N) and counts.shape==(k,))
    check(private.dtype==heads.dtype==counts.dtype==np.int64)
    check(0<k<=24 and counts.min()>0 and counts.sum()==72)
    check(0<=int(private.min()) and int(private.max())<=32767)
    check(-8*Q<=heads.min() and heads.max()<=8*Q)
    # Reinsert the individual ridges here, then remove all except one.
    h=-4*(k-1)*np.eye(N,dtype=np.int64)
    b=np.zeros(N,dtype=np.int64)
    for table in private:
        a,r=s.unpack(table)
        h+=a
        b+=r
    check(h.max()<=32771 and b.max()<=32767)
    return h,b,np.stack([heads.sum(axis=0),counts@heads])


def errors(h,b,target,numerator,den):
    check(1<=den<=72 and 0<=h.min() and h.max()<=32771 and 0<=b.min() and b.max()<=32767)
    check(-den*8*Q<=numerator.min() and numerator.max()<=den*8*Q)
    check(-8*Q<=target.min() and target.max()<=8*Q)
    check((N*32771*8+32767)*72*Q*N<2**63)
    bias=abs(numerator-den*target)
    residual=abs(h@numerator-Q*den*b)
    return (1,int(bias.any()),int((bias>0).sum()),int(bias.sum()),int(bias.max()),
            int(residual.sum()),int(residual.max()))


def summarize(rows):
    # Python ints for totals over arbitrary periods.
    return [agg(a) for a,agg in zip(zip(*rows,strict=True),(sum,sum,sum,sum,max,sum,max),strict=True)]


def train(k,data,route,q,counts,tables,targets):
    check(len(tables)==len(targets)==433 and len(route)==len(data)==len(q)==k+432)
    check(list(route[:k])==list(range(k)))
    local=np.zeros((k,s.w.SIZE),dtype=np.int64)
    heads=np.zeros((k,N),dtype=np.int64)
    stream=[]
    diagnostics=[[],[]]
    merged=sha256()
    for j,who in enumerate(route):
        local[who]+=data[j]
        heads[who]=q[j]
        t=j-k+1
        if t<0:
            continue
        h,b,fused=combine(local,heads,counts)
        # Diagnostics do not change any fused score.
        expected,right=s.unpack(tables[t])
        check(np.array_equal(h,expected) and np.array_equal(b,right))
        merged.update(np.r_[h[s.TRI],b].astype("<i4").tobytes())
        for i,den in enumerate((k,72)):
            diagnostics[i].append(errors(h,b,targets[t],fused[i],den))
        stream.append(fused)
    seq=np.array(stream,dtype=np.int64)
    check(np.array_equal(seq,seq[::-1]) and np.array_equal(seq[0],seq[216]))
    detail={}
    for name,den,rows in zip(KINDS,(k,72),diagnostics,strict=True):
        detail[name]=dict(denominator=den,forward=summarize(rows[1:217]),reverse=summarize(rows[217:]),
                          snapshots=[rows[t] for t in MARKS])
    check(k!=1 or all(row[1]==0 for rows in diagnostics for row in rows))
    return seq,dict(system=merged.hexdigest(),weights=hasharray(seq),counts=counts.tolist(),bias=detail)
