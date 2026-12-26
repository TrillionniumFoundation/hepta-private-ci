"""Construct fixed integer heads, or independently checkable nonnegative infeasibility witnesses."""
from fractions import Fraction
from math import lcm
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog

from . import bound as b

m,check=b.m,b.check


def comparisons(keys):
    groups=[]
    for j,((bit,x),rows) in enumerate(keys):
        winners=b.allowed(rows)
        outside=[i for i in range(len(x)) if i not in winners]
        if not outside:
            continue
        # The earliest winner with a given feature vector has the weakest margin requirement.
        first={}
        for i in winners:
            first.setdefault(x[i],i)
        options=[]
        for a in first.values():
            result=[]
            for r in outside:
                difference=tuple(u-v for u,v in zip(x[a],x[r],strict=True))
                result.append((difference,int(r<a),j,a,r))
            options.append(result)
        groups.append(options)
    return groups


def collapse(rows):
    selected={}
    for item in rows:
        delta,margin,*_=item
        if delta not in selected or margin>selected[delta][1]:
            selected[delta]=item
    return list(selected.values())


def feasible(items):
    if not items:
        return [0]*m.WIDTH
    x=np.array([e[0] for e in items],dtype=np.int64)
    u=np.array([e[1] for e in items],dtype=np.int64)
    result=linprog(np.ones(2*m.WIDTH),A_ub=np.c_[-x,x],b_ub=-u,method="highs")
    if not result.success:
        return None
    w=result.x[:m.WIDTH]-result.x[m.WIDTH:]
    for n in list(range(1,65))+[2**j for j in range(7,28)]:
        z=np.rint(n*w)
        if np.max(abs(z))>m.LIMIT:
            break
        q=z.astype(np.int64)
        if (x@q>=u).all():
            return q.tolist()
    return None


def dual(items):
    if not items:
        return None
    x=np.array([e[0] for e in items],dtype=np.int64)
    u=np.array([e[1] for e in items],dtype=np.int64)
    result=linprog(np.ones(len(items)),A_eq=np.vstack([x.T,u]),b_eq=[0]*m.WIDTH+[1],method="highs")
    if not result.success:
        return None
    ratios=[Fraction(float(t)).limit_denominator(10**6) for t in result.x]
    denom=lcm(*(q.denominator for q in ratios))
    coefficients=[int(q*denom) for q in ratios]
    check(min(coefficients)>=0)
    check(all(sum(a*int(b) for a,b in zip(coefficients,row,strict=True))==0 for row in x.T))
    check(sum(a*int(b) for a,b in zip(coefficients,u,strict=True))==denom)
    return [[a,*item[2:]] for a,item in zip(coefficients,items,strict=True) if a]


def accepts(q,keys):
    for (bit,x),rows in keys:
        if max(range(len(x)),key=lambda j:m.r.dot(x[j],q)) not in b.allowed(rows):
            return False
    return True


def search(keys,mode):
    groups=comparisons(keys)
    mandatory=collapse(option for group in groups if len(group)==1 for option in group[0])
    proof=dual(mandatory)
    if proof:
        return None,dict(state="infeasible",dual=proof)
    prior=m.minimal(mode)
    for label,w in (("structural",prior),("mandatory",feasible(mandatory))):
        if w is not None and accepts(w,keys):
            return list(w),dict(state="achieved",method=label)
    def score(choice):
        _,_,j,a,_=choice[0]
        return m.r.dot(keys[j][0][1][a],prior),-a
    for label,rule in (("prior",lambda options:max(options,key=score)),("earliest",lambda options:options[0]),
                       ("latest",lambda options:options[-1])):
        constraints=collapse(option for group in groups for option in rule(group))
        w=feasible(constraints)
        if w is not None and accepts(w,keys):
            return w,dict(state="achieved",method=label)
    return None,dict(state="unresolved",disjunctions=sum(len(group)>1 for group in groups))


def test_profile(all_cases,mode,tag):
    keys=[]
    data=[]
    for n in (1,2,3):
        cases=[(t,c) for t,c in all_cases[mode,n] if tag is None or int(t==2)==tag]
        keys.extend(sorted(b.assemble(cases).items()))
        data.extend(cases)
    q,report=search(keys,mode)
    report.update(keys=len(keys))
    if q is not None:
        check(len(q)==85 and max(map(abs,q))<=m.LIMIT)
        report["head"]=[[j,v] for j,v in enumerate(q) if v]
        hits={}
        for t in range(3):
            for n in (1,2,3):
                items=[c for u,c in data if t==u and len(c.state.seen)==n]
                if not items:
                    continue
                checked=m.evaluate(items,q,True)
                check(checked==m.evaluate(items,q))
                hits[b.TASKS[t]+"/"+str(n)]=sum(checked["hits"].values())
        report["hits"]=hits
    else:
        for coefficient,j,preferred,other in report.get("dual",[]):
            _,x=keys[j][0]
            values=keys[j][1]
            check(len({x[i] for i in b.allowed(values)})==1)
            check(preferred==min(b.allowed(values)) and other not in b.allowed(values))
            detail=dict(preferred=preferred,other=other,rows=values,vector=x[preferred],opponent=x[other])
            report.setdefault("witness",[]).append(detail)
    return report


def run(repo):
    start=m.a.tick()
    data=b.groups(repo)
    plans={mode:{name:test_profile(data,mode,tag) for name,tag in
                (("hidden",None),("canonical",0),("literal",1))} for mode in m.MODES}
    return plans,dict(total=m.a.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==3)
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
