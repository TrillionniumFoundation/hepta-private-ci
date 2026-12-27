"""Check every price upper bound using direct integer dominance or recorded convex combinations."""
from fractions import Fraction as F
from hashlib import sha256
from math import lcm
from pathlib import Path
from time import process_time_ns,perf_counter_ns
from collections import Counter
from itertools import product
import json
import sys
import numpy as np

BASE=Path(__file__).parent
PARTS=("prior","disjoint")
TYPES=("service_issue","mobile_data_issue","mms_issue")
ARR=("forward","reverse")
SETS=[q for q in product(range(25),repeat=3) if sum(q)==24]
LABELS=[f"{arm}/{level}/{a},{b},{c}/{kind}" for arm,level,(a,b,c),kind in product(
        ("full","demand","matched"),("H","R"),SETS,("pure","price"))]
THREE=np.asarray([all(offer) for offer in SETS])
TEST=np.tile(np.repeat(THREE,2),6)
SEATS=np.flatnonzero(TEST)


def ok(x):
    if not x:
        raise ValueError("certificate mismatch")


def load(name):
    return json.loads((BASE/(name+".json")).read_bytes())


def rebuild(mode,rank,kind,scope,actions,scores):
    label=mode+"/"+rank+"/"+kind
    record=actions[label]
    gross=scores["/".join((mode,rank,scope,kind))]
    cost=np.asarray(record["charges"][scope])
    bills=cost[:,:,:,0:25,:4]
    arrays=[]
    for a in range(3):
        for j in range(2):
            for q in SETS:
                amount=sum(bills[a,j,t,k] for t,k in enumerate(q))
                if not a:
                    amount[1]+=record["blocks"]+1
                arrays.extend([amount,amount])
    return np.column_stack([gross["loss"],gross["raw"],arrays])


def barriers(board):
    simple=np.vstack((np.zeros((1,6),dtype=np.int64),board[~TEST]))
    triple=board[TEST]
    origin=triple[:,1]-np.max(simple[:,1])
    upper=[]
    for start in range(0,len(triple),96):
        candidate=triple[start:start+96]
        subset=np.ones((len(candidate),len(simple)),dtype=bool)
        for i in (2,3,4,5):
            subset&=candidate[:,i,None]>=simple[None,:,i]
        upper.extend(candidate[:,1]-np.max(simple[None,:,1]*subset,axis=1))
    return triple,simple,origin,np.asarray(upper)


def common(seq):
    f=list(map(F,seq))
    scale=lcm(*(v.denominator for v in f))
    return [v.numerator*(scale//v.denominator) for v in f],scale


def witness(comparisons,choice):
    rate,den=common([choice["margin"],*choice["price"]])
    ok(min(rate[1:])>=0)
    coeff=[den,*[-v for v in rate[1:]]]
    edge=min(min((v.astype(object)@np.asarray(coeff,dtype=object)).tolist()) for v in comparisons)
    ok(edge==rate[0])
    if "dual" in choice:
        support=choice["dual"]
        weights,div=common(support.values())
        ok(1<=len(weights)<=5 and min(weights)>0 and sum(weights)==div)
        totals=[0]*5
        for row,amount in zip(support,weights):
            panel,index=divmod(int(row),865)
            ok(0<=panel<len(comparisons))
            vals=list(map(int,comparisons[panel][index]))
            ok(sum(x*y for x,y in zip(vals,coeff))==rate[0])
            totals=[x+amount*y for x,y in zip(totals,vals)]
        ok(min(totals[1:])>=0 and totals[0]*den==div*rate[0])
    return F(rate[0],den)


def inspect(collection,claim):
    base=np.minimum.reduce([entry[2] for entry in collection])
    direct=np.minimum.reduce([entry[3] for entry in collection])
    clean=np.maximum.reduce([entry[0][:,0] for entry in collection])==0
    def values(identifier):
        ok(TEST[identifier] and 0<=identifier<len(TEST))
        i=np.searchsorted(SEATS,identifier)
        return [triple[i,1:]-easy[:,1:] for triple,easy,*_ in collection]
    shifts={}
    tally=Counter()
    for name,proof in claim["exceptions"].items():
        index=int(name)
        shifts[index]=witness(values(index),proof)
        tally[f"dual_{len(proof['dual'])}"]+=1
    for label,mask in (("any",np.ones_like(clean)),("clean",clean)):
        constraints=claim[label]
        if not mask.any():
            ok(constraints is None)
            continue
        idx=constraints["index"]
        ok(mask[np.searchsorted(SEATS,idx)] and LABELS[idx]==constraints["tag"])
        value=witness(values(idx),constraints)
        ok(constraints["zero"]==int(max(base[mask])))
        ok(constraints["count"]==int(mask.sum()) and constraints["direct"]==int(max(direct[mask])))
        for v,i in zip(direct[mask],SEATS[mask]):
            if int(v)>value:
                ok(int(i) in shifts and shifts[int(i)]<=value)
                tally["requires_lp"]+=1
            else:
                tally["direct"]+=1
        tally[label+"_feasible"]+=int(value>0)
        tally[label+"_sets"]+=1
    return tally


def verify():
    actions=load("actions")["entries"]
    scores=load("ledger")["ledger"]
    prices=load("prices")
    for rel,digest in prices["hashes"].items():
        ok(sha256((BASE/rel).read_bytes()).hexdigest()==digest)
    stats=Counter()
    for mode,scope in product(("service_lookup","lookup"),PARTS):
        registry={}
        for order in ARR:
            domains=[rebuild(mode,order,d,scope,actions,scores) for d in TYPES]
            for tag,row in zip((*TYPES,"all"),[*domains,sum(domains)]):
                registry[order,tag]=barriers(row)
        for order,domain in product((*ARR,"both"),(*TYPES,"all","each")):
            if order!="both" and domain=="each":
                continue
            claim=prices["groups"]["/".join((mode,scope,order,domain))]
            collection=[registry[o,d] for d in (TYPES if domain=="each" else [domain])
                        for o in (ARR if order=="both" else [order])]
            stats.update(inspect(collection,claim))
    ok(stats["any_sets"]==len(prices["groups"])==52)
    return dict(checked=stats,files={s:sha256((BASE/s).read_bytes()).hexdigest() for s in
                                   ("prices.json","price_check.py")})


if __name__=="__main__":
    ok(len(sys.argv)==2)
    start=process_time_ns(),perf_counter_ns()
    code=verify()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(ns=[process_time_ns()-start[0],perf_counter_ns()-start[1]])),file=out)
    print(json.dumps(code,sort_keys=True,indent=2))
