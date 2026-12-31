"""Frozen target distribution and utility. One designated head per independent draw."""
from collections import Counter
from hashlib import sha256
import json,math,random
from fractions import Fraction
N=4096
DEN=1066
TAGS=['clean','single','both','tap','upstream']
def sha(b):return sha256(b).hexdigest()
def encoded(obj):return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
def yield_case(rng,j,kind):
    n=2**j
    a,d=rng.randint(-999,999),rng.randint(-999,999)
    off=0
    if kind in ('single','both'):
        off=rng.choice((-1,1))*rng.randint(1,268)
        if rng.randrange(4):
            z=rng.randint(-15,15)
            a,d=(-(n-1)*z,z*(1+j%2))
    if kind in ('tap','upstream'):
        a=rng.choice((-1,1))*rng.randint(1,999)
        d=0
    return (j,kind,a,d,off)
def draw(seed):
    r=random.Random(int.from_bytes(seed,'little'))
    blend=[0]*4+[1]*6+[2]*6+[3]+[4]*3
    return [yield_case(r,r.randrange(7),TAGS[r.choice(blend)]) for _ in range(N)]
def develop(t):
    r=random.Random(3713001+t)
    mix={1:['single']*5+['both','clean'],2:['both']*5+['single','clean'],
         3:['both','single']*3+['clean'],4:['clean']*7}
    return [yield_case(r,j,k) for j in range(7) for k in mix[t] for _ in range(10)]
def request(case):
    j,kind,a,d,e=case
    unit=-16384 if kind=='upstream' else 16384
    return dict(series=[a*unit,d*unit],break_role=j,offset=e,paired=kind=='both',tap=kind=='tap')
def target(j,a,d):
    x=a
    y=0
    for _ in range(1<<j):
        y=x+(y if j%2 else 0)
        x+=d
    return y
def answer(value):
    return 2 if not value else int(value<0)
def charge(mode,j):
    return int(mode[0])+((1<<j)+1 if mode[j+1] else 0)
def score(mode,case,decision):
    j,kind,a,d,e=case
    expected=answer(target(j,a,d))
    correct=int(expected==decision)
    wrong=int(not correct and decision!=2)
    abstain=1-correct-wrong
    utility=66+1000*correct+800*abstain-charge(mode,j)
    assert 0<=utility<=DEN
    return utility,correct,wrong,abstain
def paired(a,b,cases,x,y):
    assert len(cases)==len(x)==len(y)
    result={}
    for case,l,r in zip(cases,x,y):
        t=score(a,case,l)
        u=score(b,case,r)
        for k in ('total',case[1],'role'+str(case[0])):
            z=result.setdefault(k,Counter())
            z.update(n=1,old=t[0],new=u[0],old_right=t[1],new_right=u[1],
                     old_wrong=t[2],new_wrong=u[2],old_pass=t[3],new_pass=u[3],
                     loss=t[1]*(1-u[1]),gain=u[1]*(1-t[1]),changed=int(l!=r))
    return result
def isqrt_up(n):
    k=math.isqrt(n)
    return k+int(k*k<n)
def bounds(t):
    # exp(k)>40*t*(t+1) by a finite rational partial sum. No reliance on libm.
    k=[0,5,6,7,7][t]
    assert 1<=t<=4 and sum(Fraction(k**i,math.factorial(i)) for i in range(40))>40*t*(t+1)
    assert N%2==0 and N*DEN<5000000
    margin=isqrt_up(2*N*k*DEN**2)
    risk=isqrt_up((N//2)*k)
    return dict(k=k,penalty=margin,risk=risk,cap=15*N//100-risk,
                allowance=margin+(DEN*N+99)//100,alpha_denominator=40*t*(t+1))
def result(t,agg):
    assert agg['n']==N
    b=bounds(t)
    numerator=agg['new']-agg['old']
    return dict(**b,net=numerator,denominator=N*DEN,lower_numerator=numerator-b['penalty'],
                risk_upper_count=min(N,agg['loss']+b['risk']),old_denominator=N,
                promote=(numerator>b['allowance'] and agg['loss']<=b['cap']))
