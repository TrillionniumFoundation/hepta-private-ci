from flow_replay import *
from pathlib import Path
import mpmath as mp
mp.mp.dps=78
R=lambda x:mp.mpf(x.numerator)/x.denominator
def check(d,r,t):
    (lo,hi),(ll,hh)=cdfmoment(d,r,t)
    a,c,T0,m,s=map(R,[d,r,t,M,S])
    v=T0-c
    if v<=0:
        need(lo==hi==ll==hh==0,'start')
        return
    z=s*mp.sqrt(2*v)
    A=mp.erfc((a+m*v)/z)/2;B=mp.exp(-2*m*a/(s*s))*mp.erfc((a-m*v)/z)/2
    mass=A+B
    need(lo<=mass*Z<=hi,'mass')
    moment=c*mass+(B-A)*a/m
    need(ll<=moment*Z<=hh,'moment')
def verify(d):
    cases=0
    for a,r in INITIAL+POLICY:
        for i in range(0,2305,13):
            check(a,r,F(i,512))
            cases+=1
    print('integrals',cases,flush=True)
    save(d,'flow_check.json',dict(checked=cases,precision=mp.mp.dps))
