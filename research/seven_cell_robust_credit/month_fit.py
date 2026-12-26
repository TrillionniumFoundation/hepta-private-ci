"""Select monthly routes on A and B only. Freeze equal-cost expansion quotas before Test."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from month_native import BIAS,CODE,Month
from month_prepare import C,HERE,N,RULE,check,digest,pin,prefixes,put,window

OBSERVED="05cc4138dc3690c691e10b38d55bd193db2817eb7ff2f7f8b5a09d048bf81a2f"
MODEL=struct.Struct("<4B3HBii")
QUOTA=struct.Struct("<4I")
FILES=("month_cells.hepta","month_fit.py","month_native.py","month_prepare.py","month_kernel.json",
       "sense_kernel.json","sense_cells.hepta","quarter_kernel.json","quarter_cells.hepta",
       "quarter_bare.py","sense_prepare.py","MONTH_PLAN.md")
POLICIES=("before","after","half","paid","always","skip","season","linear","free","four","phase","pooled")


def scale(x):
    return sum((x[t]-x[t-1])**2 for t in range(1,13)) or 12*10**12


def loss(e,s):
    return min(1024,3072*e*e//s)


def masks(api,state):
    union=0
    for part in state:
        union=api.step("month_gather",union,part)
    # First C decision at n-1 has local phase 3 for every window.
    picks=[api.step("month_buy",union,state[(j+3)%12]) for j in range(12)]
    return [sum(((v>>bit)&1)<<j for j,v in enumerate(picks)) for bit in range(3)]


def row(api,c,x,events):
    n,stop,b=window(c)
    s=scale(x)
    state=[0]*12
    def update(t):
        y=x[t+1]
        free=loss(y-x[t-1],s)
        paid=loss(y-x[t],s)
        value=api.step("sense_credit",free,paid)
        state[t%12]=api.step("sense_memory",state[t%12],value)
        return free,value-1088
    for t in range(13,stop):
        update(t)
    h,_,_=masks(api,state)
    cycles=[]
    for j in range(b):
        seasonal=linear=pay=always=0
        for t in range(stop+1+12*j,stop+13+12*j):
            old,value=update(t)
            bought=(h>>((t-3)%12))&1
            y=x[t+1]
            seasonal+=old-loss(y-x[t-11],s)
            linear+=old-loss(y-3*x[t-1]+2*x[t-2],s)
            pay+=value*bought
            always+=value
        cycles.append((seasonal,linear,pay,always))
        events.update(struct.pack("<4h",seasonal,linear,pay,always))
    seasonal,linear,pay,always=map(sum,zip(*cycles))
    scores=[0,seasonal,linear,always]
    best=gap=0
    for u,v,_,_ in cycles:
        report=api.step("month_leave",BIAS+seasonal,BIAS+linear,BIAS+u,BIAS+v)
        current=(report>>2)&3
        check(current==scores[:3].index(max(scores[:3])),"selected free")
        seen=[0,seasonal-u,linear-v]
        excluded=report&3
        check(excluded==seen.index(max(seen)),"held winner")
        section=[0,u,v]
        check(report>>4==section[current]-section[excluded],"gap")
        best=current
        gap+=report>>4
    win=scores[best]
    four=3 if api.step("sense_pick",BIAS+win,BIAS+always) else best
    decisions=api.step("month_gate",BIAS+pay,win,gap)
    check(decisions in (0,4,6,7),"nested")
    final=masks(api,state)
    count=final[0].bit_count()+(final[0]&63).bit_count()
    values=(b,best,four,decisions,*final,count,pay-win,gap)
    return values,struct.pack("<12I",*state),stop-13,12*b


def weights(records):
    strata=defaultdict(list)
    for i,r in enumerate(records):
        if not r[3]&1:
            strata[(r[0],r[7])].append(i)
    result=bytearray(N*QUOTA.size)
    distinct=[]
    for (b,reads),indices in sorted(strata.items()):
        quota=sum(bool(records[i][3]&4) for i in indices)
        uniform=Q(quota,len(indices))
        levels=Counter(records[i][8] for i in indices)
        marginal={}
        left=quota
        for d,num in sorted(levels.items(),reverse=True):
            spend=min(left,num)
            marginal[d]=Q(spend,num)
            left-=spend
        check(left==0 and sum(marginal[records[i][8]] for i in indices)==quota,"conserve")
        for i in indices:
            p=marginal[records[i][8]]
            QUOTA.pack_into(result,i*QUOTA.size,uniform.numerator,uniform.denominator,p.numerator,p.denominator)
        distinct.append((b,reads,len(indices),quota))
    return result,distinct


def run(api,visible,folder):
    check(digest(HERE/"MONTH_PLAN.md")==RULE,"rules")
    folder.mkdir()
    states=bytearray()
    events=sha256()
    models=[]
    train=test=0
    for c,x in prefixes(visible,OBSERVED):
        values,state,na,nb=row(api,c,x,events)
        models.append(values)
        states+=state
        train+=na
        test+=nb
    data=b"".join(MODEL.pack(*r) for r in models)
    controls,groups=weights(models)
    put(folder/"heads.bin",data)
    put(folder/"states.bin",states)
    put(folder/"controls.bin",controls)
    return dict(states=pin(states),models=pin(data),weights=pin(controls),series=N,fit=train,validation=test,
                validation_cycles=events.hexdigest(),decisions=dict(Counter(r[3] for r in models)),
                extra=sum(q for _,_,_,q in groups),reads=sum(k*q for _,k,_,q in groups),
                cohorts=groups,manifest=CODE,history=OBSERVED,source={k:digest(HERE/k) for k in FILES},
                calls=dict(api.calls),authority=False)


if __name__=="__main__":
    old,q,month,src,out=map(Path,sys.argv[1:])
    m=Month(old,q,month)
    try:
        print(json.dumps(run(m,src,out),sort_keys=True,indent=2))
    finally:
        m.close()
