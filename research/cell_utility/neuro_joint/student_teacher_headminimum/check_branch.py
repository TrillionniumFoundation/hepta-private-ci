"""Verify complete case splits using original actions, without importing or running the search."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import verify as v

b,m,check=v.b,v.m,v.check


def inventory(cases,mode):
    matrices=[]
    for n in range(1,4):
        bank={}
        for i,c in cases[mode,n]:
            rows=bank.setdefault(c.features,[[0,0,0] for _ in c.counts])
            for h,value in enumerate(c.counts):
                rows[h][i]+=value
        matrices.extend(sorted(bank.items()))
    return matrices


def read(keys,matrix,node,seen,counts):
    index,data=node
    if index is None:
        counts["leaves"]+=1
        counts["terms"]+=len(data)
        combined=[0]*85
        strict=0
        for row,k in data:
            check(type(k) is int and k>0 and type(row) is int and 0<=row<len(matrix))
            diff,target=matrix[row]
            strict+=k*target
            for i,w in enumerate(diff):
                combined[i]+=k*w
        check(strict>0)
        return {i for i,w in enumerate(combined) if w}
    check(type(index) is int and 0<=index<len(keys) and index not in seen)
    counts["splits"]+=1
    features,values=keys[index]
    win={}
    outside=[]
    for j,x in enumerate(features):
        if values[j]==max(values):
            win.setdefault(x,j)
        else:
            outside.append(j)
    check(len(win)>1 and len(win)==len(data) and outside)
    fields=set()
    for (x,i),proof in zip(win.items(),data,strict=True):
        local=[(tuple(a-b for a,b in zip(x,features[j],strict=True)),int(j<i)) for j in outside]
        union=read(keys,matrix+local,proof,seen|{index},counts)
        fields.update(union)
    return fields


def check_case(cases,mode,record):
    keys=inventory(cases,mode)
    w=[0]*85
    for i,z in record["head"]:
        check(0<=i<85 and type(z) is int and 0<abs(z)<=m.LIMIT and w[i]==0)
        w[i]=z
    matrix,tallies,size=v.derive(cases,mode,w)
    check(size==len(keys))
    counts=Counter()
    edges=[]
    support={i for i,z in enumerate(w) if z}
    lower=record["lower"]
    chosen=set(record["candidate"])
    check(len(chosen)==lower)
    for expected,proof in record["cuts"]:
        checked=read(keys,matrix,proof,set(),counts)
        check(checked and sorted(checked)==expected)
        check(checked&support and checked&chosen)
        edges.append(frozenset(checked))
    visited=v.prove(edges,lower)
    check(lower<=len(support) and record["solved"]==(lower==len(support)))
    magnitude=max(map(abs,w))
    return dict(keys=size,clauses=len(edges),trace=dict(counts),proof_states=visited,
                lower=lower,upper=len(support),scores=tallies,largest=magnitude,
                int32_bytes=5*len(support),int8_bytes=2*len(support) if magnitude<128 else None)


def run(repo):
    start=m.a.tick()
    cases=b.groups(repo)
    chosen=json.loads((v.HERE/"branch.json").read_bytes())
    return {mode:check_case(cases,mode,chosen[mode]) for mode in m.MODES},dict(total=m.a.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==3)
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
