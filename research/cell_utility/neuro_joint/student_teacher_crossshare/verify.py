"""Independent check via activation indices. Uses no allocation, gate or billing code from replay."""
from collections import defaultdict
from hashlib import sha256
from math import lcm
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import sys
import json
import numpy as np

from ..student_teacher_crossstream.audit import TEACHERS, source, positions, require, split

BASE=Path(__file__).parent
CFG=np.asarray(sorted((a,b,c) for a in range(25) for b in range(25)
                      for c in range(25) if a+b+c==24))


def endpoint(series,history,j):
    # rows and histories are grouped by prior-family visibility upstream.
    fresh={}
    index=defaultdict(list)
    for i,pair in enumerate(series):
        index[pair[j]].append(i)
    for point,y in history:
        fresh[point[j]]=int(y>=2)
    distinct=list(index)
    first=[q for q in distinct if q in fresh]
    size=len(history)
    width=lambda q:(len(q) if j else 0)
    header=4+sum((8 if j else 4)+width(q) for q in fresh)
    scan=sum(4+width(pair[j]) for pair,_ in history)
    marks=np.zeros((25,3,len(series),2),dtype=np.uint8)
    fee=np.zeros((3,25,6),dtype=np.int64)
    observations={q:np.array(ix) for q,ix in index.items()}
    ordinals={q:i for i,q in enumerate(distinct)}
    for cap in range(1,25):
        n=min(len(first),cap)
        calls=ordinals[first[n-1]]+1 if n==cap else len(distinct)
        sent=sum(3+width(q) for q in distinct[:calls])
        chosen=[history[(2*i+1)*size//(cap*2)] for i in range(cap)]
        fee[0,cap]=[cap,sum(5+width(x[j]) for x,y in chosen),0,0,0,0]
        fee[1,cap]=[n,sent+calls+2*n,header,scan,calls-n,calls]
        fee[2,cap]=[n,sent+calls+sum(5+width(x[j]) for x,y in chosen[:n]),header,scan,calls-n,calls]
        for r,(pair,y) in enumerate(chosen):
            own=observations.get(pair[j])
            if own is not None:
                marks[cap,0,own,int(y>=2)]+=1
            if r<n:
                target=first[r]
                current=observations[target]
                marks[cap,1,current,fresh[target]]=1
                if own is not None:
                    marks[cap,2,own[own>=current[0]],int(y>=2)]+=1
    return marks,fee


def simulate(points,lanes,cost):
    if min(map(len,lanes))<24:
        return np.zeros((len(points),3900),dtype=np.uint8)
    choices=[]
    for j in (0,1):
        pieces=[]
        for t,past in enumerate(lanes):
            marks,f=endpoint(points,past,j)
            cost[:,j,t]+=f
            pieces.append(marks[CFG[:,t]])
        combined=sum(pieces)
        ok=combined[:,:,:,1]
        no=combined[:,:,:,0]
        choices.append(np.stack([(ok>0)&(no==0),4*ok>no],axis=3))
    # [key,split,arm,event,rule] -> [event,arm,key,split,rule]
    return np.stack(choices).transpose(3,2,0,1,4).reshape(len(points),3900)


def check(rows,ref):
    scale=lcm(*(n for n,x in rows))
    gains=np.stack([x for n,x in rows]).astype(np.int64)
    require(gains.sum(axis=0).tolist()==ref["raw"])
    require((gains<0).sum(axis=0).tolist()==ref["loss"])
    require(scale*len(rows)==ref["scale"] and len(rows)==ref["units"])
    multipliers=np.array([scale//steps for steps,_ in rows],dtype=object)
    exact=multipliers@gains.astype(object)
    require(sha256(json.dumps(exact.tolist()).encode()).hexdigest()==ref["macro_sha256"])


def verify(repo):
    policies,parts=source(repo)
    history=[positions(policies[t]) for t in TEACHERS]
    lock=json.loads((BASE/"actions.json").read_bytes())
    ledger=json.loads((BASE/"ledger.json").read_bytes())
    for name,sig in ledger["files"].items():
        require(sha256((BASE/name).read_bytes()).hexdigest()==sig)
    trace=sha256(b"CSH1")
    total=count=0
    for mode in ("service_lookup","lookup"):
        for order,direction in (("forward",1),("reverse",-1)):
            for intent in split.INTENTS:
                receipts=lock["entries"][mode+"/"+order+"/"+intent]
                seen=[]
                fees=np.zeros((2,3,2,3,25,6),dtype=np.int64)
                cases=[[],[]]
                for uids,sign in parts[intent][::direction]:
                    segments=[]
                    current=[[],[],[]]
                    points=[]
                    for uid in uids:
                        for t,lane in enumerate(history):
                            records=lane[mode,uid]
                            current[t].extend(records)
                            segments.append([y for x,y in records])
                            points.extend([x for x,y in records])
                    predictions=[]
                    status=0
                    for i in range(2):
                        past=[[entry for sig,samples in seen if not i or sig.isdisjoint(sign)
                               for entry in samples[t]] for t in range(3)]
                        status+=int(min(map(len,past))>=24)<<i
                        forecast=simulate(points,past,fees[i])
                        predictions.append(forecast)
                        start=0
                        for labels in segments:
                            n=len(labels)
                            values=np.array([4 if y>=2 else -1 for y in labels],dtype=np.int32)
                            utility=values@forecast[start:start+n].astype(np.int32)
                            cases[i].append((n,utility))
                            start+=n
                        require(start==len(points))
                    trace.update(bytes([status]))
                    packed=np.packbits(np.stack(predictions,axis=1),axis=2,bitorder="little")
                    trace.update(packed.tobytes())
                    total+=len(points)*2*3900
                    seen.append((sign,current))
                for i,k in enumerate(("prior","disjoint")):
                    require(fees[i].tolist()==receipts["charges"][k])
                    check(cases[i],ledger["ledger"]["/".join((mode,order,k,intent))])
                    count+=3900
    require(trace.hexdigest()==lock["actions"])
    return dict(verified=count,actions=total,digest=trace.hexdigest(),
                files={name:sha256((BASE/name).read_bytes()).hexdigest()
                       for name in ("ledger.json","actions.json","verify.py")})


if __name__=="__main__":
    require(len(sys.argv)==3)
    begin=process_time_ns(),perf_counter_ns()
    verified=verify(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(ns=[process_time_ns()-begin[0],perf_counter_ns()-begin[1]])),file=out)
    print(json.dumps(verified,sort_keys=True,indent=2))
