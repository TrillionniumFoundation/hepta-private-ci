"""Continuous interval extremum by sign pruning. No assumption that an extremum is a corner."""
from fractions import Fraction as F
from itertools import accumulate
from q_math import S
from q_core import need
from q_sched import GUARD
def reverse_sum(seq):
    return list(accumulate(reversed(seq)))[::-1]
def extremum(table,base,ds,r):
    n=len(ds)
    a=[1-r]*n;b=[1+r]*n
    while True:
        lo=hi=0;slopes=[];free=[];done=True
        times=list(zip(reverse_sum(a),reverse_sum(b)))
        for j,(x,y)in enumerate(times):
            k0=table.kernel(y,1)[0];k1=table.kernel(x,1)[1]
            c=-ds[j]-1
            lo+=c*(k0 if c>=0 else k1)
            hi+=(c+1)*(k1 if c+1>=0 else k0)
            need(lo<=hi,'gradient')
            slopes.append(max(-lo,hi))
            if a[j]==b[j]:continue
            if lo>=0:b[j]=a[j];done=False
            elif hi<=0:a[j]=b[j];done=False
            else:free.append(j)
        if done:break
    t=[(x+y)/2 for x,y in zip(a,b)]
    direct=center=base
    for d,(x,y),u in zip(ds,times,reverse_sum(t),strict=True):
        k=table.kernel(y if d>=0 else x)[int(d<0)]
        z=table.kernel(u)[int(d<0)]
        direct+=(d*k)//S
        center+=(d*z)//S
    cut=max(direct,center-(r.numerator*sum(slopes[j] for j in free)+r.denominator*S-1)//(r.denominator*S))
    return cut,center+80,t,len(free)
def box(table,r):
    cases=[]
    for d,(a,z)in table.rows.items():
        for i in range(1<<d):
            for j in range(2):
                lo,hi,t,free=extremum(table,int(a[i,j]),z[:,i,j].tolist(),r)
                cases.append((lo,hi,t,free,d,i,j))
    data=[]
    for head in (0,1):
        subset=[v for v in cases if v[-1]==head]
        low=min(v[0]for v in subset);hi=min(v[1]for v in subset)
        _,_,t,f,d,code,j=min(subset,key=lambda z:z[1])
        obs,_=table.m.replay(code,d,t)
        real=(2*((code>>j)&1)-1)*obs[-1,j]
        need(low-GUARD<=real*S<=hi+GUARD,'witness')
        data.append(dict(lower=low/S,upper=hi/S,ok=low>GUARD,failed=sum(v[1]+GUARD<0 for v in subset),
            undecided=sum(v[0]<=GUARD<=v[1]+2*GUARD for v in subset),
            interior_boxes=sum(v[3]>0 for v in subset),min_depth=d,min_word=code,native=float(real),
            elapsed=[float(u)for u in t]))
    return data
