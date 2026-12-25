"""Causal exact-or-defer readout. The adaptive input is a single-byte callback."""
from collections import Counter
from pathlib import Path
import sys

import numpy as np
from rank_boxes import Guard
from seven_roles import check,encode,names,neighbors,pin,put
from stream_dual import dual
from stream_search import flip
from stream_votes import ask,HERE,load
from stream_witness import evidence


def exhaustive(bank,q,reference):
    d=len(bank[0][0])-len(q)
    check(1<=d<=2,"exact grid bound")
    array=np.array([row for row,_ in bank],dtype=np.int64)
    labels=np.array([v for row,v in bank])
    cost=np.abs(array[:,:len(q)]-q).sum(1)
    n=len(bank)
    for start in range(0,256**d,1024):
        block=np.arange(start,min(start+1024,256**d))
        suffix=(block[:,None]//(256**np.arange(d)))%256
        dist=cost+np.abs(suffix[:,None,:]-array[None,:,len(q):]).sum(2)
        nearest=np.argpartition(dist*n+np.arange(n),6,axis=1)[:,:7]
        totals=np.stack([(labels[nearest]==v).sum(1) for v in range(labels.max()+1)],axis=1)
        different=np.flatnonzero(totals.argmax(1)!=reference)
        if len(different):
            return suffix[different[0]].tolist()
    return None


def decide(bank,q,guard):
    ans=ask(bank,q,guard)
    if ans is not None:
        return dict(stop="rank",pred=ans)
    pair=evidence(bank,q)
    if pair is not None:
        return dict(take="pair",pair=pair)
    suffix=bank[0][0][len(q):]
    initial=neighbors(bank,q+suffix)[0]
    if len({y for _,y in bank})==2:
        pair=flip(bank,q,10)
        if pair is not None:
            return dict(take="coordinate",pair=pair)
        try:
            result=dual(bank,q,initial,600)
        except RuntimeError:
            return dict(take="unresolved")
        if "tree" in result:
            return dict(stop="separation",pred=initial,**result)
        return dict(take="mixed",pair=[suffix,result["other"]],examined=result["examined"])
    if len(suffix)<=2:
        alternate=exhaustive(bank,q,initial)
        if alternate is None:
            return dict(stop="grid",pred=initial)
        return dict(take="grid",pair=[suffix,alternate])
    return dict(take="unresolved")


def consume(bank,prefix,next_byte,guard,counts):
    query=list(prefix)
    last=None
    while True:
        result=decide(bank,query,guard)
        counts["LP_calls"]+=result.get("examined",0)
        if "stop" in result:
            counts[result["stop"]]+=1
            return dict(last=last,used=len(query)-len(prefix),proof=result)
        counts[result["take"]]+=1
        if "pair" in result:
            a,b=result["pair"]
            check(len(query)+len(a)==len(query)+len(b)==len(bank[0][0]),"suffix")
            check(neighbors(bank,query+a)[0]!=neighbors(bank,query+b)[0],"distinct")
        last=result
        value=next_byte()
        check(type(value) is int and 0<=value<=255,"input")
        query.append(value)


def run(visible,orders,provided,lib,out):
    pins=load(HERE/"seven_live_predictions.json")
    for name,path in (("visible",visible),("orders",orders),("provided",provided)):
        check(pin(path.read_bytes())==pins[name],"input")
    public,requests,provider=map(load,(visible,orders,provided))
    guard=Guard(lib)
    report=Counter()
    entries={}
    for key in names:
        src=public[key]
        records=[]
        for j,g,lite,size in requests[key]:
            if size==0:
                records.append(dict(used=0,proof=dict(stop="parent",pred=lite)))
                continue
            issued=[]
            def next_byte():
                check(len(issued)<size,"overrun")
                v=provider[key][str(j)][len(issued)]
                issued.append(v)
                return v
            item=consume(src["bank"],src["c"][j],next_byte,guard,report)
            check(len(issued)==item["used"],"accounting")
            records.append(item)
        entries[key]=records
    put(out,entries)
    return dict(digest=pin(encode(entries)),metrics=dict(report),guard_calls=guard.calls,
                totals={k:sum(row["used"] for row in table) for k,table in entries.items()},
                files={name:pin((HERE/name).read_bytes()) for name in
                    ("stream_dual.py","stream_search.py","ordered_exact.py","stream_witness.py",
                     "rank_boxes.py","stream_votes.py","seven_roles.py","seven_live_predictions.json")})


if __name__=="__main__":
    print(encode(run(*map(Path,sys.argv[1:]))).decode(),end="")
