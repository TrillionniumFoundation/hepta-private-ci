"""Exact decomposition of inherited forecasts on a Q32 grid, with unaltered experts."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from reg68_trial import EXPERTS,History,G
from reg68_source import read
from reg67_pool import U,Pool,load
from lineage_source import check,digest,wire

ROOT=Path(__file__).resolve().parent


def archive(labels,fns,expected):
    state=History()
    carry=Pool(fns,EXPERTS)
    stages=[]
    for g in range(4):
        fresh=Pool(fns,EXPERTS)
        rows=[]
        for j in range(G):
            inputs=state.propose()
            q=carry.propose(inputs)
            r=fresh.propose(inputs)
            y=labels[g*G+j]
            rows.append((tuple(inputs.values()),r,q,y))
            state.observe(y)
            fresh.observe(y)
            carry.observe(y)
        check(list(carry.weights)==expected["weights"][g])
        check(fresh.loss[0]==expected["blocks"][g]["sums"]["reset"])
        check(sum((q-y*U)**2 for x,r,q,y in rows)==expected["blocks"][g]["sums"]["inherit"])
        check(sum(q!=r for x,r,q,y in rows)==expected["blocks"][g]["changes"])
        stages.append(rows)
    return stages


def pair(rows):
    a=b=delta=0
    for inputs,r,q,y in rows:
        a+=2*(q-r)*(r-y*U)
        b+=(q-r)**2
        delta+=(q-y*U)**2-(r-y*U)**2
    check(delta==a+b)
    return a,b


def direct(ab,i):
    a,b=ab
    return i*(a*U+i*b)


def profile(terms):
    check(all(b>0 for a,b in terms))
    objective=lambda i:max(direct(ab,i) for ab in terms)
    # Integer convex search with first-minimizer ties, then complete enumeration.
    l,h=0,U
    while l<h:
        j=(l+h)//2
        if objective(j)<=objective(j+1):
            h=j
        else:
            l=j+1
    exact,count,first,last=None,0,None,None
    for j in range(U+1):
        v=objective(j)
        if exact is None or v<exact[0]:
            exact=v,j
        if v<0:
            count+=1
            if first is None:
                first=j
            last=j
    check(exact==(objective(l),l))
    bound=min([U]+[(-a*U-1)//b for a,b in terms])
    check(max(0,bound)==count)
    check(not count or (first==1 and last==count))
    # The continuous maximum changes active quadratic only at their intersections.
    points={Fraction(0),Fraction(1)}
    for a,b in terms:
        points.add(Fraction(-a,2*b))
        for c,d in terms:
            if b!=d:
                points.add(Fraction(c-a,b-d))
    val,t=min((max(x*(a+x*b) for a,b in terms),x) for x in points if 0<=x<=1)
    check((val<0)==all(a<0 for a,b in terms))
    check(val*U**2<=exact[0])
    return dict(terms=terms,improves=count,minimax=l,grid=str(exact[0]),continuous=str(t),value=str(val))


def run(labels,fns,expected):
    stages=archive(labels,fns,expected)
    terms=[pair(row) for row in stages[1:]]
    joint=tuple(map(sum,zip(*terms,strict=True)))
    p=[profile([row]) for row in terms]
    result=profile(terms)
    pooled=profile([joint])
    # Evaluate the chosen fractions directly in Q32, including the equality endpoints.
    tests=sorted({0,1,U//4,U//2,U-1,U,*[d[k] for d in p+[result,pooled] for k in ("minimax","improves")]})
    for row,ab in zip(stages[1:],terms,strict=True):
        for i in tests:
            loss=sum(((U-i)*r+i*q-y*U**2)**2-((r-y*U)*U)**2 for x,r,q,y in row)
            check(loss==direct(ab,i))
    windows=[]
    edges=[0,48,336,1344,4032,G]
    for rows,full in zip(stages[1:],terms,strict=True):
        lists=[pair(rows[i:j]) for i,j in zip(edges,edges[1:])]
        check(tuple(map(sum,zip(*lists,strict=True)))==full)
        windows.append(lists)
    return dict(source=digest(expected),stages=p,joint=result,aggregate=pooled,
                edges=edges,windows=windows,direct=tests,grid_size=U+1)


if __name__=="__main__":
    labels,meta=read(Path(sys.argv[1]))
    prior=json.loads((ROOT/"reg68_score.json").read_bytes())
    check(prior["source"]==meta)
    sys.stdout.buffer.write(wire(run(labels,load(Path(sys.argv[2])),prior["result"])))
