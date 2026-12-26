"""Integer reference for the receipt-only experiment. The host gets no precomputed routes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from quarter_prepare import rows,check,pin,digest,put,HERE
from sense_prepare import dump

PLAN="a25f3c53901b92c39865d5bcfb2a5bfe19ed836a1d8e278a2de374454733c960"
TIME=(*range(5,9),*range(10,14),*range(15,23))


def scale(x):
    return sum((x[t]-x[t-1])**2 for t in range(1,5)) or 4000000000000


def reference(x):
    denom=scale(x)
    def loss(v):
        return min(1024,v*v*1024//denom)
    gain=[loss(x[t+1]-x[t-1])-loss(x[t+1]-x[t])-64 for t in TIME]
    initial=gain[:4]
    rule=[int(v+sum(initial)>0) for v in initial]
    b=rule[1:]+rule[:1]
    reward=sum(u*v for u,v in zip(gain[4:8],b,strict=True))
    count=sum(b)
    candidate=(rule[2:]+rule[:2])*2
    order=[1]*4+b+(candidate if reward>0 else [0]*8)
    cat=(2 if count==4 else 0) if reward>0 else 1 if reward<0 else 3 if count==0 else 4
    values=[v*q for v,q in zip(gain,order,strict=True)]
    return cat,order,values,gain,candidate


def summation(acc,order,values,gain,candidate):
    for name,l,r in (('A',0,4),('B',4,8),('C',8,16)):
        acc[name+'_reads']+=sum(order[l:r])
        acc[name+'_net']+=sum(values[l:r])
    acc['C_always']+=sum(gain[8:])
    acc['C_always_reads']+=8
    net=sum(values[8:])
    proposal=sum(g*v for g,v in zip(gain[8:],candidate,strict=True))
    acc['C_without_B']+=proposal
    acc['C_without_B_reads']+=sum(candidate)
    acc['C_versus_skip_'+('positive' if net>0 else 'negative' if net<0 else 'tie')]+=1
    acc['adopted']+=int(sum(values[4:8])>0)
    acc['missed_gain']+=max(0,proposal-net)
    acc['adopted_loss']+=max(0,-net)
    acc['cases']+=1


def run(repo,output):
    check(digest(HERE/"SIGNED_ADAPT_PLAN.md")==PLAN,"protocol changed")
    first={}
    all_cases=Counter()
    subset=Counter()
    kinds=Counter()
    trace=sha256()
    sample=[]
    details=[]
    for i,(past,future) in enumerate(zip(rows(repo,"Train"),rows(repo,"Test"),strict=True)):
        x=past[-16:]+future
        k,o,v,g,c=reference(x)
        kinds[k]+=1
        summation(all_cases,o,v,g,c)
        record=struct.pack("<I16B16h",i+1,*o,*v)
        trace.update(record)
        block=i//3000
        if k!=block%4 or block in first:
            continue
        first[block]=i+1
        sample.append(dict(id=i+1,values=x))
        summation(subset,o,v,g,c)
        details.append(dict(identifier=i+1,group=block,kind=k,read=sum(o[4:8]),
                            B=sum(v[4:8]),C=sum(v[8:]),expected=pin(record)))
    check(list(first)==list(range(8)) and all_cases['cases']==24000,"missing signed sample")
    data=dump(sample)
    put(output,data)
    return dict(full=dict(all_cases),subset=dict(subset),types=dict(kinds),sample=pin(data),records=details,
                all_trace=trace.hexdigest(),plan=PLAN,source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
