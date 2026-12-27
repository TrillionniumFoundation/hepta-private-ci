"""Sharp joint sensitivity of the six locked Brier contrasts to a completely missing station."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

from sample_calendar import SITES,check,slots,wire
from sample_score import Q,D,CONTROL,row,sign
from sample_guard import project

EMPTY="t8i6-tipf"
ZERO=((0,0),)*len(CONTROL)


def advantage(vals):
    u,v=vals["decision"]
    return tuple((vals[k][0]-u,vals[k][1]-v) for k in CONTROL)


def single(p,a,b,c):
    check(0<p<Q)
    obs=dict(parent=p,y=(a,b,c),pred=p if a!=b else a*Q,retained=a!=b)
    return advantage(row(obs,project)["raw"])


def add(*terms):
    return tuple((sum(v[i][0] for v in terms),sum(v[i][1] for v in terms))
                 for i in range(len(CONTROL)))


def multiply(n,x):
    return tuple((n*a,n*b) for a,b in x)


def dominates(v,w):
    return all(sign(a-c,b-d)>=0 for (a,b),(c,d) in zip(v,w,strict=True))


def choices(p,upper):
    # Order by both forecasts agreeing, only A right, only B right.
    # Reflect the labels to put p on the left. The choice of c then fixes the parent residual.
    p=min(p,Q-p)
    if upper:
        return single(p,1,1,1),single(p,0,1,0),single(p,1,0,0)
    return single(p,1,1,0),single(p,1,0,1),single(p,0,1,1)


def envelope(n,p,upper):
    both,left,right=choices(p,upper)
    return {(n-i-j,i,j):add(multiply(n-i-j,both),multiply(i,left),multiply(j,right))
            for i in range(n+1) for j in range(n-i+1)}


def signs(delta):
    return tuple(sign(*z) for z in delta)


def assess(known,count,p,upper):
    possibilities=envelope(count,p,upper)
    check(len(possibilities)==(count+1)*(count+2)//2)
    rows={}
    feasible=[]
    failed=Counter()
    for mix,value in possibilities.items():
        ok=True
        for label,(baseline,with_missing) in known.items():
            fields=add(baseline,value if with_missing else ZERO)
            rows.setdefault(label,[]).append(fields)
            tests=signs(fields)
            if min(tests)<=0:
                ok=False
            for k,s in zip(CONTROL,tests,strict=True):
                if s<=0:
                    failed[label+"."+k]+=1
        if ok:
            feasible.append(mix)
    def bound(items):
        z=items[0]
        for t in items[1:]:
            if sign(t[0]-z[0],t[1]-z[1])*(1 if upper else -1)>0:
                z=t
        return z
    return dict(checked=len(possibilities),strict_all=feasible,nonwinning=failed,
                marginal={k:dict(zip(CONTROL,map(bound,zip(*vs,strict=True)),strict=True))
                          for k,vs in rows.items()})


def run(score):
    check(score["loss_gate"] is False and score["denominator"]==D*D)
    obs=score["details"]
    design={t:s for i in range(3) for t,s,_ in slots(i)}
    check(len(design)==48 and len(obs)==36 and set(obs)=={t for t,s in design.items() if s!=EMPTY})
    def base(s):
        items=[advantage(row["raw"]) for k,row in obs.items() if design[k]!=s]
        src=score["overall"] if s is None else score["without"][s]
        z=add(*items)
        check(len(items)==src["n"] and z==advantage(src["totals"]))
        return z,s!=EMPTY
    tables={"all":base(None),**{s:base(s) for s in SITES}}
    m={"all":tables["all"]}
    return dict(denominator=D*D,n_missing=12,criterion_unchanged=True,
                full_optimistic=assess(m,12,1,True),full_pessimistic=assess(m,12,1,False),
                all_optimistic=assess(tables,12,1,True),all_pessimistic=assess(tables,12,1,False))


def challenge():
    pts=(1,Q//8,Q//2,7*Q//8,Q-1)
    raw={(p,a,b,c):single(p,a,b,c) for p in pts for a,b,c in product(range(2),repeat=3)}
    # Check against unrestricted enumeration, including fixed p at five operating points.
    tested=0
    for p in (*pts,None):
        vectors=[v for k,v in raw.items() if p is None or k[0]==p]
        full={add(x,y,z) for x,y,z in product(vectors,repeat=3)}
        for upper in (True,False):
            candidates=set(envelope(3,p or 1,upper).values())
            check(candidates<=full)
            for item in full:
                check(any((dominates(y,item) if upper else dominates(item,y)) for y in candidates))
            tested+=len(full)
    k=assess({"demo":(ZERO,True)},12,1,True)
    check(k["checked"]==91 and k["strict_all"])
    return dict(one=len(raw),triples=len(raw)**3+len(pts)*8**3,checked_distinct=tested,
                mixtures=k["checked"],demo_strict=len(k["strict_all"]))


if __name__=="__main__":
    result=run(json.loads(Path(sys.argv[1]).read_bytes())) if len(sys.argv)==2 else challenge()
    sys.stdout.buffer.write(wire(result))
