"""Exact lower mass propagation under independent changes, and synchronized repeats."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from . import train as t

d,a,g,HERE,check=t.d,t.a,t.g,t.HERE,t.check
N,M,S=g.N,g.M,g.S
FILES=("selection.json","audit.json","stress.py","test_stress.py","train.py","grid.py","dynamic.py",
       "../student_teacher_roc/robust.json")
BREAKS=(1,4,8,16)


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def arrays(raw,packet):
    selection=json.loads((HERE/"selection.json").read_bytes())
    check(selection["files"]==t.identity() and t.metadata(packet)==selection["packet"])
    entry=selection["trials"][str(selection["selected"])]
    k=entry["radius"]
    check(k==t.g.lattice(selection["selected"])[0])
    policy=packet[2*a.N:]
    check(t.metadata(policy)==entry["policy"])
    moves=struct.unpack_from("<"+"h"*a.N,packet)
    check(min(moves)>=-2*k and max(moves)<=2*k)
    laws={}
    for name,row in zip(a.KINDS,t.previous.load(raw),strict=True):
        weights=[0]*(4*k+1)
        for i,mass in zip(moves,row,strict=True):
            weights[2*k+i]+=mass
        dist=d.rates(weights,a.TOTAL)
        stable=d.summary(d.trace(policy,k,[dist]*M),a.EPS)
        check(t.encode(stable)==entry["mechanisms"][name]["measures"])
        laws[name]=dict(whole=weights,digits=dist)
    return policy,k,laws


def event(policy,k,j):
    check(-2*k<=j<=2*k)
    x=0
    for p in range(M+1):
        act=d.LOCAL if x<-k else d.USE if x>k else policy[p*(2*k+1)+x+k]
        if act!=d.ASK:
            check(act in (d.LOCAL,d.USE))
            return p,int(act==d.USE)
        x+=j
    raise ValueError("no decision")


def repeated(policy,k,row,eps):
    # All potential probes share one T drawn once per period.
    accepted=active=probes=0
    total=sum(row)
    for i,mass in enumerate(row):
        if mass:
            r,used=event(policy,k,i-2*k)
            accepted+=used*mass
            active+=(N-r)*used*mass
            probes+=r*mass
    def bounds(v,limit):
        val=Q(v,total)
        check(0<=val<=limit)
        return max(Q(0),val-limit*eps),min(Q(limit),val+limit*eps)
    return dict(declare=bounds(accepted,1),active=bounds(active,N),pilot=bounds(probes,M),
                sent=bounds(active+probes,N))


def change(policy,k,old,new,m,eps):
    trace=d.trace(policy,k,[old]*m+[new]*(M-m))
    measures=d.summary(trace,eps,m)
    accept,reject,missing=trace
    # Probes that finish at t occupy boards 1 to t. After admission every remaining board sends.
    for name,start,end in (("past",0,m),("future",m,N)):
        duration=end-start
        used=measures["before" if start==0 else "after"]
        measures[name+"_fraction"]=tuple(v/duration for v in used)
        value=sum(accept)*duration+sum(min(duration,max(0,j-start))*v for j,v in enumerate(reject))
        lo=max(Q(0),Q(value,S)-M*duration*eps)
        hi=min(Q(duration),Q(value+duration*missing,S)+M*duration*eps)
        check(0<=lo<=hi<=duration and used[0]<=lo and used[1]<=hi)
        measures[name+"_sent"]=(lo,hi)
    left,right=measures["past_sent"],measures["future_sent"]
    total=measures["sent"]
    check(left[0]+right[0]<=total[1] and left[1]+right[1]>=total[0])
    return measures


def run(raw,packet):
    files=identity()
    policy,k,models=arrays(raw,packet)
    shifts={}
    for one in ("hidden","one"):
        for other in ("independent","sizes"):
            for r,s in ((one,other),(other,one)):
                shifts[r+"_to_"+s]={j:t.encode(change(policy,k,models[r]["digits"],models[s]["digits"],j,a.EPS))
                                    for j in BREAKS}
    repeats={r:t.encode(repeated(policy,k,row["whole"],a.EPS)) for r,row in models.items()}
    check(files==identity())
    return dict(files=files,grid=t.GRID,repeats=repeats,shifts=shifts)


if __name__=="__main__":
    output=run(*(Path(v).read_bytes() for v in sys.argv[1:3]))
    print(json.dumps(output,sort_keys=True,indent=2))
