"""Exact one-dimensional integer feasibility with fixed candidate tie order."""
from time import perf_counter_ns,thread_time_ns

import numpy as np

from ..student_teacher_headvisible import bound as b

m,check=b.m,b.check
WIDTH=m.WIDTH
CAP=m.LIMIT
INF=1<<46
METHODS=("direct","add","clear","folded","adapter")
FIELDS=("first","stable","limit","fallback","changed","l1","largest","penalty")
CLOCKS=("direction","threshold","write","total")


def tick():
    return thread_time_ns(),perf_counter_ns()


def time_since(pair):
    return [thread_time_ns()-pair[0],perf_counter_ns()-pair[1]]


def constraints(keys,d,strict):
    rows=[]
    slopes=[]
    required=[]
    starts=[]
    for (_,x),values in keys:
        score=[m.r.dot(z,d) for z in x]
        best=score.index(max(score))
        legal=b.allowed(values)
        check(best in legal)
        choices=(best,) if strict else legal
        for j,bad in enumerate(x):
            if j in choices:
                continue
            starts.append(len(rows))
            for i in choices:
                delta=[u-v for u,v in zip(x[i],bad,strict=True)]
                a=score[i]-score[j]
                if strict:
                    a=7*a+j-i
                    check(a>0)
                rows.append(delta)
                slopes.append(a)
                required.append(int(j<i))
    return tuple(np.array(z,dtype=np.int64) for z in (rows,slopes,required,starts))


def bound(base,d):
    check(np.max(abs(base))<=CAP and 0<np.max(abs(d))<=3*7)
    columns=np.flatnonzero(d)
    return np.min((CAP-base[:,columns]*np.sign(d[columns]))//np.abs(d[columns]),axis=1)


def intervals(deficit,slopes,starts):
    # Bad interval of one illegal opponent j. Each legal i must fail its comparison.
    # For s>0, t*s<b iff t<=floor((b-1)/s). For s<0 use t>floor(b/s).
    lo=np.zeros_like(deficit)
    hi=np.full_like(deficit,INF)
    p=slopes>0
    n=slopes<0
    h=slopes==0
    hi[:,p]=(deficit[:,p]-1)//slopes[p]
    lo[:,n]=deficit[:,n]//slopes[n]+1
    hi[:,h]=np.where(deficit[:,h]>0,INF,-1)
    return np.maximum.reduceat(lo,starts,axis=1),np.minimum.reduceat(hi,starts,axis=1)


def complement(lo,hi,limits):
    periods=[]
    for start,end,limit in zip(lo,hi,limits,strict=True):
        start=np.maximum(start,0)
        end=np.minimum(end,limit)
        keep=start<=end
        start,end=start[keep],end[keep]
        first=0
        while first<=limit:
            conflict=end[(start<=first)&(end>=first)]
            if not len(conflict):
                break
            first=int(conflict.max())+1
        last=int(end.max(initial=-1))+1
        periods.append([first if first<=limit else -1,last if last<=limit else -1])
    return np.array(periods,dtype=np.int64)


def thresholds(base,d,system,method):
    if method=="direct":
        return np.zeros((len(base),2),dtype=np.int64),np.zeros(len(base),dtype=np.int64)
    check(base.dtype==d.dtype==np.int64)
    rows,slopes,required,starts=system
    deficit=required-base@rows.T
    if method in ("folded","adapter"):
        check((slopes>0).all())
        level=np.maximum(0,((deficit+slopes-1)//slopes).max(axis=1))
        limits=bound(base,7*d) if method=="folded" else np.full(len(base),INF-1,dtype=np.int64)
        check((level<INF).all())
        chosen=np.where(level<=limits,level,-1)
        return np.stack([chosen,chosen],axis=1),limits
    limits=bound(base,d)
    lo,hi=intervals(deficit,slopes,starts)
    return complement(lo,hi,limits),limits


def solve(base,d,system,method):
    start=tick()
    anchor=base
    if method=="clear":
        anchor=base.copy()
        anchor[:,d!=0]=0
    part=time_since(start)
    tick1=tick()
    periods,limits=thresholds(anchor,d,system,method)
    timing=time_since(tick1)
    tick2=tick()
    fallback=periods[:,0]<0
    step=np.maximum(periods[:,0],0)
    premium=method in ("folded","adapter")
    penalty=step if premium else np.zeros_like(step)
    if method=="direct":
        output=np.tile(d,(len(base),1))
    else:
        output=anchor+step[:,None]*(7 if premium else 1)*d
        output[fallback]=d
    write=time_since(tick2)
    total=time_since(start)
    # Above this point output is ready. The diagnostics below are outside the hot path.
    magnitude=int(abs(output).max())
    if method=="adapter":
        check(4*WIDTH*magnitude+6*int(penalty.max())<2**63)
    else:
        check(magnitude<=CAP)
    diff=abs(output-base)
    facts=np.column_stack([periods,limits,fallback,(diff!=0).sum(axis=1),diff.sum(axis=1),
                           diff.max(axis=1),penalty])
    return output,facts,[part,timing,write,total]
