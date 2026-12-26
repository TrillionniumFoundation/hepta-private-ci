"""Check the frozen matrices, endpoint rates and linear certificates without LP or MILP."""
from collections import defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from . import bound as b

m,check=b.m,b.check


def check_envelope(records,sections):
    # A line segment upper-bounds all linear candidates if it does at both endpoints.
    # An attainable midpoint using one fixed maximizing rule proves equality throughout.
    left=F(0)
    for lo,hi,a,d in sections:
        x,y=F(lo),F(hi)
        check(x==left and x<y<=1)
        midpoint=(x+y)/2
        for p in (x,midpoint,y):
            total=0
            for (air,normal,syn) in records.values():
                total+=max((1-p)*normal[j]+p*syn[j] for j,u in enumerate(air) if u==max(air))
            check(total==a+d*p)
        left=y
    check(left==1)


def matrix(cases,bit,frozen):
    records={}
    for t,case in cases:
        key=int(bit and t==2),case.features
        values=records.setdefault(key,[[0]*len(case.counts) for _ in range(3)])
        for j,n in enumerate(case.counts):
            values[t][j]+=n
    witness=defaultdict(int)
    for air,left,right in records.values():
        best=max(zip(air,left,right,strict=True))
        for i,value in enumerate(best):
            witness[i]+=value
    check([witness[i] for i in range(3)]==frozen["preserve"])
    check(frozen["visible"]==len(records))
    check_envelope(records,frozen["envelope"])
    return records


def best(values):
    triples=list(zip(*values,strict=True))
    return [j for j,k in enumerate(triples) if k==max(triples)]


def unachievable(keys,linear):
    total=[0]*85
    margin=0
    for t,j,a,h in linear["dual"]:
        check(type(t) is int and t>0)
        (_,x),values=keys[j]
        candidates=best(values)
        check(a==min(candidates) and h not in candidates and all(x[i]==x[a] for i in candidates))
        margin+=t*int(h<a)
        for i in range(85):
            total[i]+=t*(x[a][i]-x[h][i])
    check(margin>0 and not any(total))
    return dict(required=margin,contradiction=0,pairs=len(linear["dual"]))


def achieved(keys,records,linear):
    weight=[0]*85
    for i,w in linear["head"]:
        check(type(w) is int and 0<abs(w)<=m.LIMIT and not weight[i])
        weight[i]=w
    for (_,x),values in keys:
        scores=[sum(u*v for u,v in zip(row,weight,strict=True)) for row in x]
        check(scores.index(max(scores)) in best(values))
    for (n,t),batch in records.items():
        measured=m.evaluate(batch,weight,True)
        check(linear["hits"][b.TASKS[t]+"/"+str(n)]==sum(measured["hits"].values()))
    return dict(columns=sum(v!=0 for v in weight),largest=max(map(abs,weight)),states=len(keys))


def run(repo):
    stamp=m.a.tick()
    cases=b.groups(repo)
    limits=json.loads((b.HERE/"bound.json").read_bytes())["rows"]
    linear=json.loads((b.HERE/"linear.json").read_bytes())
    submissions={}
    for mode in m.MODES:
        evaluated={}
        for profile,bit in (("hidden",None),("canonical",False),("literal",True)):
            keys=[]
            records=defaultdict(list)
            for n in (1,2,3):
                rows=cases[mode,n]
                entry=limits[mode+"/"+str(n)]["matrix" if bit is None else "with_bit"]
                matrices=matrix(rows,bit is not None,entry)
                selected=[((0,x),v) for (hint,x),v in matrices.items() if bit is None or hint==bit]
                keys.extend(sorted(selected))
                for t,case in rows:
                    if bit is None or (t==2)==bit:
                        records[n,t].append(case)
            item=linear[mode][profile]
            check(item["keys"]==len(keys))
            if item["state"]=="achieved":
                attested=achieved(keys,records,item)
            elif item["state"]=="infeasible":
                attested=unachievable(keys,item)
            else:
                check(item["state"]=="unresolved")
                attested={}
            evaluated[profile]=dict(result=item["state"],proof=attested)
        submissions[mode]=evaluated
    return submissions,dict(total=m.a.elapsed(stamp))


if __name__=="__main__":
    check(len(sys.argv)==3)
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
