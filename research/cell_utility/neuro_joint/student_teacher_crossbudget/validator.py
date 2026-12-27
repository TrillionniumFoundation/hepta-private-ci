"""Verifier for compact ledgers, Pareto exclusion and simultaneous rational price envelopes."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from collections import Counter
from base64 import b64decode
from math import lcm
from pathlib import Path
import zlib
import json
import sys
from time import process_time_ns,perf_counter_ns
import numpy as np

ROOT=Path(__file__).parent
DOM=("service_issue","mobile_data_issue","mms_issue")
ORDER=("forward","reverse")
CAP=sorted((q for q in product(range(25),repeat=3) if 1<=sum(q)<=24),key=lambda x:(sum(x),x))
NAMES=[f"{arm}/{h}/{a},{b},{c}/{rule}" for arm,h,(a,b,c),rule in product(
        ("full","demand","matched"),("H","R"),CAP,("pure","price"))]
TRI=np.asarray([all(q) for _ in range(6) for q in CAP for _ in range(2)])
SUB=np.flatnonzero(~TRI)
IDX=np.flatnonzero(TRI)


def ensure(cond):
    if not cond:
        raise ValueError("bad budget proof")


def load(n):
    return json.loads((ROOT/n).read_bytes())


def ledgers(actions,ledger,mode,part):
    cases={}
    for order in ORDER:
        combo=[]
        for domain in DOM:
            tag="/".join((mode,order,part,domain))
            record=ledger[tag]
            raw=zlib.decompress(b64decode(record["data"],validate=True))
            ensure(sha256(raw).hexdigest()==record["digest"])
            value,bad=np.frombuffer(raw,dtype="<i4").reshape(2,len(TRI))
            entry=actions["/".join((mode,order,domain))]
            unit=np.asarray(entry["charges"][part],dtype=np.int64)
            receipt=np.zeros((3,2,len(CAP),4),dtype=np.int64)
            for t in range(3):
                for k in range(1,25):
                    locations=np.flatnonzero(np.asarray(CAP)[:,t]==k)
                    receipt[:,:,locations,:]+=unit[:,:,t,k,None,:4]
            receipt[0,:,:,1]+=entry["blocks"]+1
            table=np.column_stack((value,np.repeat(receipt.reshape(-1,4),2,axis=0),bad))
            cases[order,domain]=table
            combo.append(table)
        cases[order,"all"]=sum(combo)
    return cases


def bounds(z):
    # Drop repeated cost vectors from the rival menu, then take all nondominated points.
    allcost=z[SUB,1:5]
    unique,reverse=np.unique(allcost,axis=0,return_inverse=True)
    gross=np.zeros(len(unique),dtype=np.int64)
    np.maximum.at(gross,reverse.ravel(),z[SUB,0])
    positive=gross>0
    unique=unique[positive]
    gross=gross[positive]
    rival=np.column_stack((gross,unique))
    peak=np.zeros(len(IDX),dtype=np.int64)
    pay=z[IDX,1:5]
    frontier=0
    for line in rival:
        cheaper=np.all(unique<=line[1:],axis=1)
        if np.any(gross[cheaper]>line[0]) or np.sum(gross[cheaper]==line[0])>1:
            continue
        frontier+=1
        fits=np.all(pay>=line[1:],axis=1)
        peak[fits]=np.maximum(peak[fits],line[0])
    nominal=z[IDX,0]-max(0,int(z[SUB,0].max()))
    return nominal,z[IDX,0]-peak,z[IDX,-1]!=0,frontier+1


def rational(seq):
    pieces=list(map(F,seq))
    den=lcm(*(x.denominator for x in pieces))
    return den,[int(x*den) for x in pieces]


def feasibility(table,candidate,answer):
    divisor,n=rational([answer["margin"],*answer["price"]])
    ensure(min(n[1:])>=0)
    coef=[divisor,*[-x for x in n[1:]]]
    worst=None
    for board in table:
        limit=sum(int(a)*abs(b) for a,b in zip(abs(board[:,:5]).max(axis=0),coef))
        if max(map(abs,coef))<2**62 and limit<2**62:
            net=board[:,:5]@np.asarray(coef,dtype=np.int64)
        else:
            net=board[:,:5].astype(object)@np.asarray(coef,dtype=object)
        gap=int(net[candidate])-max(0,int(net[SUB].max()))
        worst=gap if worst is None else min(worst,gap)
    ensure(n[0]==worst)
    return F(n[0],divisor)


def check_cut(table,candidate,answer):
    # A sparse dual is enough for the upper bound even if one did not trust the search.
    div,w=rational(answer["dual"].values())
    ensure(sum(w)==div and 1<=len(w)<=5 and min(w)>0 and TRI[candidate])
    accum=[0]*5
    for amount,key in zip(w,answer["dual"]):
        s,k=map(int,key.split("/"))
        ensure(0<=s<len(table) and (k==-1 or (0<=k<len(TRI) and not TRI[k])))
        d=table[s][candidate,:5]-(table[s][k,:5] if k!=-1 else 0)
        accum=[x+amount*int(y) for x,y in zip(accum,d)]
    ensure(min(accum[1:])>=0 and F(accum[0],div)==F(answer["margin"]))
    return F(accum[0],div)


def audit(choices,stats,case):
    details=Counter()
    low=np.minimum.reduce([s[0] for s in stats])
    edge=np.minimum.reduce([s[1] for s in stats])
    clean=~np.logical_or.reduce([s[2] for s in stats])
    ensure(case["kept"]==[x[3] for x in stats])
    cuts={int(q):check_cut(choices,int(q),proof) for q,proof in case["cuts"].items()}
    details["cuts"]=len(cuts)
    for kind,valid in (("any",np.ones_like(clean)),("strict",clean)):
        picked=case[kind]
        if not valid.any():
            ensure(picked is None)
            continue
        candidate=picked["index"]
        ensure(candidate in IDX[valid] and NAMES[candidate]==picked["model"])
        ensure(picked["allowed"]==valid.sum())
        ensure(low[valid].max()==picked["zero"] and edge[valid].max()==picked["direct"])
        best=feasibility(choices,candidate,picked)
        for i,cap in zip(IDX[valid],edge[valid]):
            if int(cap)>best:
                ensure(int(i) in cuts and cuts[int(i)]<=best)
                details["cut_proof"]+=1
            else:
                details["direct_proof"]+=1
        details[kind+"_feasible"]+=int(best>0)
        details[kind+"_checked"]+=1
    return details


def verify():
    actions=json.loads((ROOT.parent/"student_teacher_crossshare/actions.json").read_bytes())["entries"]
    score=load("ledger.json")
    authority=load("prices.json")
    for file,stamp in authority["files"].items():
        ensure(sha256((ROOT/file).read_bytes()).hexdigest()==stamp)
    tally=Counter()
    for mode,part in product(("service_lookup","lookup"),("prior","disjoint")):
        tables=ledgers(actions,score["groups"],mode,part)
        stats={tag:bounds(row) for tag,row in tables.items()}
        for key,case in authority["groups"].items():
            m,p,o,d=key.split("/")
            if (m,p)!=(mode,part):
                continue
            for_stats=[(order,domain) for domain in (DOM if d=="each" else (d,))
                       for order in (ORDER if o=="both" else (o,))]
            tally.update(audit([tables[t] for t in for_stats],[stats[t] for t in for_stats],case))
    ensure(tally["any_checked"]==52)
    return dict(counts=tally,files={f:sha256((ROOT/f).read_bytes()).hexdigest()
                       for f in ("prices.json","validator.py")})


if __name__=="__main__":
    ensure(len(sys.argv)==2)
    before=process_time_ns(),perf_counter_ns()
    result=verify()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(dict(ns=[process_time_ns()-before[0],perf_counter_ns()-before[1]])),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
