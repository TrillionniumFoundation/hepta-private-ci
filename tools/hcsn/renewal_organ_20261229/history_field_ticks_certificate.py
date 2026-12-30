"""Integer endpoint projections for the archived two-owner price constraint only."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import struct,sys,json
Q=2**24
W=(838861,33554,1677722)
BASE=3690984
LOW=-373188
HIGH=13086232
PERIOD=3103
DIRECTION=(80,279,153)
def need(v):
    if not v:raise ValueError('invalid input or invalid certificate')
def add(a,b):
    return tuple(u+v for u,v in zip(a,b))
def endpoint(w):
    t,e,r=w
    return 2*t+10*e+r
def cost4(w):
    t,e,r=w
    return 9*t*t+14*e*e-4*e*r+6*r*r
def branches(n):
    need(type(n) is int)
    e0=(279*n)//3103
    for e in (e0,e0+1):
        t=(12*n-124*e+16)//33
        w=t,e,n-2*t-10*e
        yield cost4(w),w
def projection(n):
    a,b=branches(n)
    need(a[0]!=b[0])
    return min(a,b)[1]
def priced(n):
    need(type(n) is int and -BASE<=n<=HIGH)
    d=projection(n);w=add(W,d)
    c=cost4(d)
    need(endpoint(w)==BASE+n)
    ok=min(w)>=0 and max(w)<=Q and c<=4*Q*Q
    need(ok==(LOW<=n<=HIGH))
    return {'N':n,'requested':BASE+n,'ok':ok,'delta':d,'candidate':[0,*w],'cost4':c}
def commands(ds):
    need(type(ds)is list and len(ds)<=100000)
    n=0;trace=[]
    for d in ds:
        need(type(d)is int and -Q<=d<=Q)
        if not -BASE<=n+d<=HIGH:
            trace.append(dict(d=d,ok=False,N=n,reason='endpoint',weights=[0,*add(W,projection(n))]));continue
        f=priced(n+d)
        if f['ok']:n+=d
        trace.append(dict(d=d,ok=f['ok'],N=n,weights=[0,*add(W,projection(n))]))
    return trace
def verify_prices(raw):
    z=json.loads(raw);out=[]
    for name,row in z['metrology'].items():
        w=row['coefficients'];goal=Fraction(row['target']);u=list(map(Fraction,w[1:]))
        prior=list(map(Fraction,[.05,.002,.1]));d=[a-b for a,b in zip(u,prior)]
        gap=endpoint(u)-goal
        n2=cost4(d)/4
        hashed=sha256(struct.pack('<dddd',*w)).hexdigest()
        need((hashed==row['gated'])==row['same'])
        if row['norm2'] is not None:
            def fr(r):return Fraction(int(r['numerator']),int(r['denominator']))
            need(fr(row['norm2'])==n2 and abs(gap)==abs(fr(row['gap'])))
        amt=round(goal*Q)
        old=tuple(round(x*Q) for x in u)
        q=priced(amt-BASE)
        q['rounded_endpoint_error']=endpoint(old)-amt
        q['naive_independent']=[0,*old]
        q['binary64_gap']=str(gap)
        q['binary64_norm2']=str(n2)
        q['arm']=name
        out.append(q)
    return out
def check(full=True):
    need(BASE==endpoint(W))
    tab=[];gap=None;max_err=[0,0,0];max_total=0
    for n in range(PERIOD):
        (lo,a),(hi,b)=sorted(branches(n))
        need(lo<hi and endpoint(a)==n and projection(n+PERIOD)==add(a,DIRECTION))
        need(projection(-n)==tuple(-x for x in a))
        need(projection(n+1)[1]>=a[1])
        gap=hi-lo if gap is None else min(hi-lo,gap)
        for j,x in enumerate(a):max_err[j]=max(max_err[j],abs(PERIOD*x-DIRECTION[j]*n))
        # Independent cross-check against a larger neighborhood than the two branches.
        best=None
        for e in range(279*n//3103-3,279*n//3103+4):
            t0=(12*n-124*e)//33
            for t in range(t0-2,t0+4):
                w=t,e,n-2*t-10*e
                key=cost4(w),w
                best=key if best is None else min(best,key)
        need(best==(lo,a));tab.append(a)
    for j in [0,2]:
        need(PERIOD*W[j]-max_err[j]-BASE*DIRECTION[j]>0)
        need(PERIOD*(Q-W[j])-max_err[j]-HIGH*DIRECTION[j]>0)
    need(not priced(LOW-1)['ok'] and priced(LOW)['ok'] and priced(HIGH)['ok'])
    for n in [-BASE,LOW-1,LOW,0,HIGH]:
        d=projection(n);max_total=max(max_total,cost4(d))
    cap=[(HIGH*x+e+PERIOD-1)//PERIOD for x,e in zip(DIRECTION,max_err)]
    t,e,r=cap;bound=9*t*t+14*e*e+4*e*r+6*r*r
    need(bound<4*Q*Q and cap[1]+W[1]<Q)
    cycle=[1,1,-2];v=(0,0,0)
    for x in cycle:v=add(v,projection(x))
    need(v==(-1,0,2) and endpoint(v)==0 and commands(cycle)[-1]['weights']==[0,*W])
    result={'period':PERIOD,'gap4_min':gap,'max_abs_residual_times_period':max_err,
            'bound_abs_delta':cap,'bound_cost4':bound,'domain':[-BASE,HIGH],'accepted':[LOW,HIGH],
            'initial':[0,*W],'endpoint':BASE,'cycle':cycle,'incremental_drift':v,
            'fixed_origin':commands(cycle),'cases':[priced(n)for n in [-BASE,LOW-1,LOW,0,HIGH]]}
    if full:
        double=tab+[add(u,DIRECTION)for u in tab];counts=Counter()
        for i,(t,e,r)in enumerate(tab):
            for j,(a,b,c)in enumerate(tab):
                u,v,w=double[i+j]
                counts[t+a-u,e+b-v,r+c-w]+=1
        need(sum(counts.values())==PERIOD**2 and all(endpoint(v)==0 for v in counts))
        result['two_step_residue_pairs']=PERIOD**2
        result['nonzero_loops']=PERIOD**2-counts[0,0,0]
        result['drift_histogram']=[[list(x),n]for x,n in sorted(counts.items())]
    return result
if __name__=='__main__':
    if len(sys.argv)>1:
        print(json.dumps(commands(json.loads(sys.argv[1])),separators=(',',':')))
    else:
        v=check()
        raw=Path(__file__).with_name('history_field_ticks.json').read_bytes()
        need(sha256(raw).hexdigest()=='41be01908c5d06c0ded35977a642525743805d9ff0a4289e2500823a64078c76')
        v['targets']=verify_prices(raw)
        print(json.dumps(v,separators=(',',':')))
