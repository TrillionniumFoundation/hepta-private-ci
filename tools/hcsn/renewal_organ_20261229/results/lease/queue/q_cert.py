"""Independent validation of unsafe schedules and certificate minimality."""
import numpy as np
from fractions import Fraction as F
from q_core import need
from q_math import S
from q_sched import cuts,solve,pricebook,potential,busy,GUARD
def check_path(m,r,C,case):
    d=case['depth'];idx=case['code'];s=case['initial_active'];q=case['debt'];j=case['head']
    offer=case['offers'];mask=0
    for i,h in enumerate(q[:-1]):
        a=busy(idx,d,i,s)
        req=(offer>>i)&1
        need(max(0,h+req*(1+a)-1)==q[i+1]<=C,'queue trace')
        if req and a:mask|=1<<i
    need(mask==case['heavy'],'mask')
    dt=[1+r*(b-a)for a,b in zip(q,q[1:])]
    z,_=m.replay(idx,d,dt)
    sign=2*((idx>>j)&1)-1
    observed=float(sign*z[-1,j])
    need(case['bound']-GUARD<=observed*S<=case['bound']+GUARD+80,'budget')
    return observed
def small(table,r,C,book):
    """Exhaust offers, independent exact integer multiplication, each end debt."""
    checks=0
    for d in (1,2,3):
        n=2*d
        for start in (0,1):
            for ban in (0,0x5555):
                a,terms=book[d]
                u=potential(d,C,start,ban,terms)[0]
                D=table.rows[d][1]
                for k in range(1<<d):
                    best={}
                    for q0 in range(C+1):
                        for offered in range(1<<n):
                            q=[q0]
                            for i in range(n):
                                heavy=busy(k,d,i,start)
                                job=(offered>>i)&1
                                if heavy and job and ((ban>>i)&1 or q[-1]==C):job=0
                                q.append(max(0,q[-1]+job*(1+heavy)-1))
                            for j in (0,1):
                                value=0
                                for i in range(n):
                                    stamp=F(n-i)+r*(q[-1]-q[i])
                                    x=int(D[i,k,j])
                                    value+=x*table.kernel(stamp)[int(x<0)]//S
                                state=q[-1],j
                                best[state]=min(best.get(state,value),value)
                            checks+=1
                    need(all(int(u[q,k,j])==v for(q,j),v in best.items()),'small oracle')
    return checks
def verify(table,r,C,periodic=False):
    m=table.m;book=pricebook(table,r,C)
    baseline=solve(book,C)
    cert=cuts(book,C,periodic)
    cases=cert.pop('negative');clauses=cert.pop('clauses')
    K=cert['rejections']
    # Independent check of the lower bound for every cheaper calendar.
    masks=[x for x in range(1<<cert["period"])if x.bit_count()<K]
    missed=[m for m in masks if all(m&k for k in clauses)]
    need(not missed and cert['safe']['ok'],'minimality')
    chosen=[]
    for t in cases:
        val=check_path(m,r,C,t)
        need(val<0,'bad cut')
        chosen.append([t['depth'],t['code'],t['head'],t['initial_active'],t['debt'][0],
                        t['offers'],t['heavy'],t['bound']])
    cert.update(raw=baseline,unsafe_witnesses=chosen,all_cheaper_masks=len(masks),
          safe_native_min_path=check_path(m,r,C,cert['safe']),raw_native_min_path=check_path(m,r,C,baseline))
    return cert
