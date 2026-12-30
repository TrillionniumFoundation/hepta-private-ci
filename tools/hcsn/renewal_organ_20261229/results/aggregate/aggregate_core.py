"""Exact arithmetic on previously graded aggregate summaries, no private examples."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction as F
from math import isqrt
import json
ROOT=Path(__file__).resolve().parent
def check(value,msg):
    if not value:raise ValueError(msg)
def frozen():
    b=(ROOT/'aggregate_input.json').read_bytes()
    check(sha256(b).hexdigest()=='809e2ac7ff92a7e0bd7946682249b5c3e9959602f5138d1eeb18bf63badff057','aggregates')
    return json.loads(b)['results']
def emit(data):print(json.dumps(data,sort_keys=True,indent=1,default=str))
def root(v,prec=24):
    v=F(v)
    s=10**prec
    k=isqrt(v.numerator*s*s//v.denominator)
    return F(k,s),F(k+1,s)
def risk(w,l):
    m=w-2*l
    lo,hi=root(1+(w+4*l-m*m)/9)
    return m-3*(hi-1),m-3*(lo-1)
COST=F(1,100)
LIMIT=F(1,20)
M=F(1,12);S=F(61,60)
def tangent(z):return z-(z-M)**2/(6*S)-3*(S-1)**2/(2*S)
POINTS=(1,-2,0)
FX=tuple(map(tangent,POINTS))
def avg(probs,values):return sum(p*t for p,t in zip(probs,values))
def probabilities(r):return tuple(F(x,r['n']) for x in (r['wins'],r['losses'],r['n']-r['wins']-r['losses']))
def point(w,l):
    lin=avg((w,l,1-w-l),FX)
    a,b=risk(w,l)
    check(lin<=b,'tangent')
    return dict(loss_rate=l,win_rate=w,raw_fee_break_even=w-2*l,ndu_fee_interval=[a,b],
                linear_fee_floor=lin,raw_net=w-2*l-COST,ndu_net_lower=a-COST,linear_net=lin-COST,
                passed_counts=(l<LIMIT and w-2*l>COST),passed_risk=(l<LIMIT and a>COST))
def represent(rows):
    return tuple(point(*probabilities(v)[:2])for v in rows)
if __name__=='__main__':
    data=frozen()
    scores={k:point(*probabilities(r)[:2]) for k,r in data.items()}
    mix={}
    for profile,vals in [('paired',POINTS),('tangent',FX)]:
        for pair in ['negative1','negative4']:
            lo=min(avg(probabilities(data[d+'/'+pair+'/parent']),vals) for d in ('audio','fsdd'))
            hi=max(probabilities(data[d+'/'+pair+'/parent'])[1] for d in ('audio','fsdd'))
            tol=max(0,(lo-COST)/(lo-vals[1]))
            tau=max(0,(LIMIT-hi)/(1-hi))
            mix[profile+'/'+pair]=dict(worst_on_observed=lo,unseen_gain_limit=tol,unseen_harm_limit=tau,
                                       unseen_including_coverage=min(tol,tau,F(1,100)))
    emit(dict(parameters=dict(cost=COST,loss_ceiling=LIMIT,tangent=FX),scores=scores,robust_mix=mix))
