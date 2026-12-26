"""Exact packing and covering witnesses for a monotone decision on equally likely bits."""
from fractions import Fraction as Q
from hashlib import sha256
from math import lcm
from pathlib import Path
import json

HERE=Path(__file__).parent
FILES=("DEPENDENCE.md","selection.json","coupling.py","test_coupling.py")


def check(test):
    if not test:
        raise ArithmeticError("invalid binary dependence witness")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def decision(policy,word):
    n=0
    for t,row in enumerate(policy):
        action=row[n]
        if action!="T":
            check(action in ("L","A"))
            return action=="A"
        n+=(word>>t)&1
    raise ArithmeticError("unresolved tree")


def positions(mask):
    while mask:
        k=mask&-mask
        yield k.bit_length()-1
        mask^=k


def minimal(events,depth):
    check(len(events)==1<<depth and events[-1] and not events[0])
    core=[]
    for word,flag in enumerate(events):
        smaller=[events[word^(1<<j)] for j in positions(word)]
        if not flag:
            check(not any(smaller))
        elif not any(smaller):
            core.append(word)
    return core


def cover(events,depth):
    # Fractional packing with all-one resources. An integer-scaled dual gradient
    # chooses entering columns, and rational pivoting preserves exact feasibility.
    masks=minimal(events,depth)
    count=len(masks)
    columns=[tuple(positions(v)) for v in masks]+[(j,) for j in range(depth)]
    basis=list(range(count,count+depth))
    inverse=[[Q(int(i==j)) for j in range(depth)] for i in range(depth)]
    visited=set()
    bland=False
    for step in range(10000):
        basic=[sum(row) for row in inverse]
        check(min(basic)>=0)
        dual=[sum((inverse[i][j] for i,k in enumerate(basis) if k<count),Q(0)) for j in range(depth)]
        scale=lcm(*(v.denominator for v in dual))
        weights=[int(v*scale) for v in dual]
        key=tuple(sorted(basis))
        if key in visited:
            bland=True
        visited.add(key)
        best=0
        enter=None
        for j,items in enumerate(columns):
            gain=(scale if j<count else 0)-sum(weights[k] for k in items)
            if gain>best:
                best=gain
                enter=j
                if bland:
                    break
        if enter is None:
            break
        vector=[sum(row[j] for j in columns[enter]) for row in inverse]
        _,_,leave=min((basic[i]/v,basis[i],i) for i,v in enumerate(vector) if v>0)
        pivot=[v/vector[leave] for v in inverse[leave]]
        for i,d in enumerate(vector):
            if i!=leave and d:
                inverse[i]=[v-d*t for v,t in zip(inverse[i],pivot,strict=True)]
        inverse[leave]=pivot
        basis[leave]=enter
    else:
        raise ArithmeticError("pivot budget exceeded")
    primal={masks[k]:v for k,v in zip(basis,basic,strict=True) if k<count and v>0}
    size=sum(primal.values())
    check(size>=1 and min(dual)>=0 and size==sum(dual))
    check(all(events[mask] for mask in primal))
    for i in range(depth):
        check(sum(v for k,v in primal.items() if k&(1<<i))<=1)
    for k,live in enumerate(events):
        if live:
            check(sum(weights[j] for j in positions(k))>=scale)
    return dict(packing={k:str(v) for k,v in primal.items()},cover=list(map(str,dual)),
                total=str(size),minimal=count,steps=step)


def run():
    files=identity()
    record=json.loads((HERE/"selection.json").read_bytes())
    policy=record["adaptive"]["policy"]
    outcomes=[decision(policy,w) for w in range(65536)]
    active=cover(outcomes,16)
    inactive=cover([not t for t in reversed(outcomes)],16)
    A,B=Q(active["total"]),Q(inactive["total"])
    possible={}
    for name,interval in record["rates"].items():
        estimates=[]
        for point in interval:
            p=Q(point,record["probability_grid"])
            estimates.append([str(max(Q(0),1-B*(1-p))),str(min(Q(1),A*p))])
        possible[name]=estimates
    scale=record["probability_grid"]
    values=record["rates"]
    robust=[]
    for j in (0,1):
        h=Q(values["hidden"][j],scale)
        i=Q(values["independent"][1-j],scale)
        s=Q(values["sizes"][1-j],scale)
        waive=min(Q(1),Q(1,20)/max(i,s))
        check(63*(h-i)>1)
        robust.append(dict(test=str(waive),worst=str(waive*(63*(h-i)-1))))
    check(identity()==files)
    return dict(files=files,active=active,inactive=inactive,ranges=possible,robust=robust)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
