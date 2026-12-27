"""Recompute GEPA evidence, frontier and deletion rankings without importing the engine or the HIA image."""
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import sys

from deferred_check import HERE,wire
from fremont_reference import YEARS,direct,recorded
from scale_audit import check
from settle_split_check import digest

MODELS = ["X","L0","L1","L4","L16","M"]
STARTS = ("X","L1")


def sufficient(groups):
    return [(sum(abs(t[2]-t[1]) for t in g),20*len(g)+sum(t[1] for t in g),len(g)) for g in groups]


def independent(name,tables):
    d,u = sum(t[0] for t in tables),sum(t[1] for t in tables)
    def key(g,x):
        a,b,n = tables[g]
        if name=="M":
            return int(Fraction(4096*a,n))
        if name=="X":
            return x*4096
        mult = Fraction(int(name[1:]),8)
        return int((a+mult*d)*4096*(20+x)/(b+mult*u))
    return key


def reference(start,year,info,b,pre):
    check(info["year"]==year and info["start"]==start)
    transcript = info["transcript"]
    check(digest(wire(transcript))==info["hash"] and len(info["moves"])==5)
    table = {}
    def metric(name,j):
        requests = [(g,b[g][j//2][0],b[g][j//2][1]) for g in range(8) if g//4==j%2]
        rank = independent(name,pre)
        best = min(requests,key=lambda row:(-rank(row[0],row[2]),row[1]))[0]
        cost = 20
        for g in range(j%2*4,j%2*4+4):
            if g!=best:
                _,x,y = b[g][j//2]
                cost += abs(x-y)
        return cost
    def batch(want,indices):
        label,key,values = next(stream)
        check(want==label and sorted(key)==list(indices) and all(type(j)==int for j in key))
        check(wire([metric(want,j) for j in key])==wire(values))
        for j,val in zip(key,values,strict=True):
            check(table.setdefault((want,j),val)==val)
        return sum(values)
    stream = iter(transcript)
    admitted = [start]
    visited = {start}
    tails = {start:batch(start,range(6,10))}
    for parent,new in info["moves"]:
        check(parent in admitted and new not in visited)
        x = batch(parent,range(6))
        parity = sum((-1)**i*table[parent,i] for i in range(6))
        sign = 1 if parity>=0 else -1
        proposed = next(v for step in range(1,6) for v in
                        [MODELS[(MODELS.index(parent)+step*sign)%6]] if v not in visited)
        check(new==proposed)
        visited.add(new)
        if batch(new,range(6))<x:
            admitted.append(new)
            tails[new] = batch(new,range(6,10))
    check(next(stream,None) is None and admitted==info["accepted"] and len(visited)==6)
    check(info["calls"]==60+4*len(admitted) and info["gepa"]==min(tails,key=tails.get))
    best = {v:[] for v in admitted}
    subsets = 0
    for v in admitted:
        for k in range(4):
            worst = min(sum(table[start,j]-table[v,j] for j in retained)
                        for retained in combinations(range(10),10-k))
            subsets += len(list(combinations(range(10),k)))
            best[v].append(min(best[v]+[worst]))
    check(subsets==info["subsets"] and wire(best)==wire(info["values"]))
    check(info["choices"]==[max(admitted,key=lambda v:best[v][k]) for k in range(4)])
    return dict(calls=info["calls"],subsets=subsets,accepted=len(admitted),
                changes=[int(v!=info["gepa"]) for v in info["choices"]])


def verify(folder,book):
    wanted = {str(y)+p+".csv" for p in "AB" for y in YEARS}
    check({f.name for f in folder.iterdir()}==wanted)
    check(book["native"]==digest((HERE/"fremont_rank_kernel.json").read_bytes()))
    check(book["gepa"]==recorded("fremont_rank_smoke.json")["gepa"])
    check(sorted(book["years"])==list(map(str,YEARS)))
    result = {}
    load_calls,offsets = 0,0
    for y in YEARS:
        parts = book["years"][str(y)]
        a,b = [direct(folder,y,p)[1] for p in "AB"]
        ab = [k+v for k,v in zip(a,b,strict=True)]
        pre,post = sufficient(a),sufficient(ab)
        check(digest(wire(pre))==parts["A"] and digest(wire(post))==parts["AB"])
        inputs = [[(g,b[g][j//2]) for g in range(8) if g//4==j%2] for j in range(10)]
        check(parts["inputs"]==digest(wire(inputs)))
        entries = parts["search"]
        check(sorted(entries)==sorted(STARTS))
        result[y] = {s:reference(s,y,entries[s],b,pre) for s in STARTS}
        for info in entries.values():
            offsets += len(info["accepted"])*4
            load_calls += sum(len(index)*4 for name,index,_ in info["transcript"] if name.startswith("L"))
    check(book["operations"]==dict(remaining=offsets,load_score=load_calls))
    return dict(checks=result,book=digest(wire(book)),counts=book["operations"])


if __name__=="__main__":
    summary = verify(Path(sys.argv[1]),recorded("fremont_rank_lock.json"))
    print(json.dumps(summary,sort_keys=True,indent=2))
