"""Verify signal bounds against all menu members and credited prefix lengths."""
from fractions import Fraction as F
from itertools import product
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys
import resource
from math import gcd
import numpy as np

from .mix_check import menus,HERE,valid
from ..student_teacher_crossstream.audit import source,positions,TEACHERS


def prefixes(repo):
    data,blocks=source(repo)
    tables=[positions(data[t]) for t in TEACHERS]
    summary={}
    for topic,series in blocks.items():
        seen=[]
        for groups in (series,series[::-1]):
            observations=[0]*3
            for k,(ids,_) in enumerate(groups):
                if min(observations)>=24:
                    break
                for j,index in enumerate(tables):
                    observations[j]+=sum(len(index["service_lookup",uid]) for uid in ids)
            else:
                raise ArithmeticError("no common activation")
            seen.append([1,k,sum(observations),observations])
        indicators=[seen[0][:k]!=seen[1][:k] for k in (1,2,3,4)]
        summary[topic]=dict(prefixes=seen,distinguishes=indicators,
                            external_bindings=[2*r[2] for r in seen])
    return summary


def verify_noise(data,certificate):
    p=F(certificate["accuracy"])
    w=F(certificate["forward"])
    strategy=certificate["plan"]
    valid(F(1,2)<=p<=1 and 0<=w<=1 and len(strategy)<=2)
    valid(all(i in data and j in data and F(u)>0 for i,j,u in strategy))
    valid(sum(F(u) for i,j,u in strategy)==1)
    lhs=sum(F(u)*(p*data[i][0]+(1-p)*data[j][0]) for i,j,u in strategy)
    rhs=sum(F(u)*((1-p)*data[i][1]+p*data[j][1]) for i,j,u in strategy)
    best=sum(max(w*s*a+(1-w)*(1-s)*b for a,b in data.values()) for s in (p,1-p))
    valid(min(lhs,rhs)==F(certificate["cap"])==best)
    return p,best


def poly(s,t):
    return [s[0]*t[0],s[0]*t[1]+s[1]*t[0],s[1]*t[1]]


def sub(u,v):
    return [x-y for x,y in zip(u,v)]


def algebraic(points,record):
    # Adjacent exposed edges give an exact root of the oriented determinant.
    # Reject a proposed root unless both the local crossing and every
    # competing decision's separating inequality hold there.
    left,right=[F(record[k]["accuracy"]) for k in ("lower","upper")]
    def pair(i,j):
        a,b=points[i]
        c,d=points[j]
        return (c,a-c),(b,d-b)
    i,j,_=record["upper"]["plan"][0]
    k,l,_=record["upper"]["plan"][1]
    a,b=pair(i,j)
    c,d=pair(k,l)
    if a[0]+a[1]*left<0:
        i,j,k,l=k,l,i,j
        a,b,c,d=c,d,a,b
    det=sub(poly(a,d),poly(b,c))
    norm=gcd(*det)
    z,y,x=[v//norm for v in det]
    def eval_det(t):
        return z+t*(y+x*t)
    valid(eval_det(left)<=0<eval_det(right))
    valid(min(y+2*x*t for t in (left,right))>0)
    for t in (left,right):
        valid(a[0]+a[1]*t>0>b[0]+b[1]*t and c[0]+c[1]*t<0<d[0]+d[1]*t)

    def nonnegative(value):
        c0,c1,c2=value
        if x==0:
            r=F(-z,y)
            return c0+c1*r+c2*r*r>=0
        m=F(c1)-F(c2*y,x)
        n=F(c0)-F(c2*z,x)
        if m==0:
            return n>=0
        cross=-n/m
        if cross<left:
            return m>0
        if cross>right:
            return m<0
        return m*eval_det(cross)<=0

    # Weight the forward difference by -b and the reverse by a.
    # If the maximizing pair has value zero, mixing cannot win at the root.
    for h in points:
        for r,s in (pair(h,j),pair(i,h)):
            valid(nonnegative(sub(poly(b,r),poly(a,s))))
    return dict(ascending=[z,y,x],bracket=[str(left),str(right)],pairs=[[i,j],[k,l]])


def evidence(data,g):
    p,i,j=g["deterministic"]
    p=F(p)
    left=p.numerator
    right=p.denominator-left
    a,b=data[i]
    c,d=data[j]
    valid(a>0>=b and d>0>=c)
    valid(min(left*a+right*c,right*b+left*d)==0)
    valid(max(left,right)*max(abs(x) for row in data.values() for x in row)<2**61)
    options=np.asarray(list(data.values()),dtype=np.int64)
    for f,r in data.values():
        valid(not np.any(((left*f+right*options[:,0])>0)&((right*r+left*options[:,1])>0)))
    lo,x=verify_noise(data,g["lower"])
    hi,y=verify_noise(data,g["upper"])
    valid(x<=0<y and 0<hi-lo<=F(1,2**24) and lo<=p)
    return algebraic(data,g)


def prices(rows,candidates,rivals,item):
    if item["state"]=="positive":
        rates=list(map(F,item["rates"]))
        valid(len(rates)==6 and min(rates)>=0)
        for d,i in enumerate(item["chosen"]):
            valid(i in candidates)
            def value(k):
                row=rows[d][k]
                return row[0]-sum(v*p for v,p in zip(row[2:],rates))
            margin=value(i)-max(map(value,rivals))
            valid(margin==F(item["differences"][d])>0)
        valid(len(item["chosen"])==len(item["differences"])==2)
        return
    valid(item["state"] in ("blocked","disjoint"))
    bank=set(rivals)
    def proof(arms,terms):
        total=F(0)
        left=F(0)
        costs=[F(0)]*6
        for d,j,w in terms:
            amount=F(w)
            valid(d in arms and j in bank and amount>0)
            total+=amount
            a,b=rows[d][arms[d]],rows[d][j]
            left+=amount*(a[0]-b[0])
            costs=[v+amount*(s-t) for v,s,t in zip(costs,a[2:],b[2:])]
        valid(total==1 and min(costs)>=0 and left<=0)
    def remain(d,exceptions):
        peer=np.asarray([rows[d][j] for j in rivals],dtype=np.int64)
        skip=dict(exceptions)
        valid(set(skip)<=set(candidates) and len(skip)==len(exceptions))
        survivors=[]
        for i in candidates:
            if i in skip:
                proof({d:i},skip[i])
            elif not np.any((peer[:,0]>=rows[d][i][0])&np.all(peer[:,2:]<=rows[d][i][2:],axis=1)):
                survivors.append(i)
        return survivors
    if item["state"]=="blocked":
        valid(item["side"] in (0,1) and not remain(item["side"],item["duals"]))
    else:
        valid(not item["pending"])
        expected=set(product(*(remain(d,item["duals"][d]) for d in (0,1))))
        for i,j,terms in item["pairs"]:
            expected.remove((i,j))
            proof({0:i,1:j},terms)
        valid(not expected)


def verify(repo,out):
    start,cpu=perf_counter_ns(),process_time_ns()
    documents=[(HERE/name).read_bytes() for name in ("signal.json","signal_prices.json")]
    report,price=map(json.loads,documents)
    valid(prefixes(repo)==report["prefixes"])
    counts=Counter()
    roots={}
    for key,rows,candidates,opponents in menus():
        c=report["menus"].pop(key)
        r=price.pop(key)
        if not candidates:
            valid(c is None and r is None)
            counts["empty"]+=1
            continue
        benchmark=[max(side[j][0] for j in opponents) for side in rows]
        valid(len(c['rivals'])==len(c['chosen'])==2)
        valid(all(k in opponents and rows[d][k][0]==benchmark[d] for d,k in enumerate(c["rivals"])))
        points={i:(rows[0][i][0]-benchmark[0],rows[1][i][0]-benchmark[1]) for i in candidates}
        maxima=[max(v[d] for v in points.values()) for d in (0,1)]
        valid(maxima==c["best"] and c["perfect"]==min(maxima))
        valid(all(points[i][d]==maxima[d] for d,i in enumerate(c["chosen"])))
        if c["perfect"]>0:
            roots[key]=evidence(points,c)
            counts["positive_zero"]+=1
        prices(rows,candidates,opponents,r)
        counts[r["state"]]+=1
    valid(not report["menus"] and not price)
    result=dict(digests=[sha256(s).hexdigest() for s in documents],counts=dict(counts),roots=roots,
                wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(result,flush=True)
    with (out/"signal_verified.json").open("x") as f:
        print(json.dumps(result,sort_keys=True),file=f)


if __name__=="__main__":
    verify(Path(sys.argv[1]),Path(sys.argv[2]))
