"""Optimize a bounded contrast over the precommitted eight-by-eight ordered histogram."""
from bisect import bisect_left
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

import numpy as np
from scipy.optimize import linprog
from scipy import __version__

from ..student_teacher_survey import contrast as c

HERE=Path(__file__).parent
check,m,t=c.check,c.m,c.t
FIRST,SECOND=75,95
NAMES=("hidden","one","independent","sizes")
K,U,W,R=1070,65535,1<<46,10**15
FILES=("PLAN.md","__init__.py","fit.py","test_fit.py","../student_teacher_survey/contrast.py",
       "../student_teacher_survey/verified.json","../student_teacher_survey/gate.json",
       "../student_teacher_survey/validation.json","../student_teacher_slope/selection.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def partition(weights):
    n=len(weights[0])
    check(n>=8 and n%2==1 and len(weights)==4)
    mixture=list(map(sum,zip(*weights,strict=True)))[1:-1]
    count=sum(mixture)
    check(count>0)
    points=[0]
    cumulative=0
    for i,nobs in enumerate(mixture,1):
        cumulative+=nobs
        while len(points)<=5 and 6*cumulative>=count*len(points):
            points.append(i)
    points.append(n-2)
    check(len(points)==7 and points==sorted(points))
    return points


def collect(row,points):
    out=[0]*8
    for i,v in enumerate(row):
        out[bisect_left(points,i)]+=v
    check(sum(row)==sum(out))
    return out


def atoms(compact):
    good={}
    other={}
    for i,x in enumerate(compact):
        for j,y in enumerate(compact):
            if i!=j and i//2==j//2:
                continue
            row=[u*v for u in x for v in y]
            tag=NAMES[i]+"_"+NAMES[j]
            (good if i>=2 and j<2 else other)[tag]=row
    check(len(good)==4 and len(other)==8)
    return good,other


def vertices(good,other,high):
    side=SECOND if high else FIRST
    result={k:[100*x for x in row] for k,row in (good if high else other).items()}
    for up,a in good.items():
        for down,b in other.items():
            result[up+"/"+down]=[side*x+(100-side)*y for x,y in zip(a,b,strict=True)]
    return result


def rounded(values,n):
    values=[max(Q(0),Q(float(x))) for x in values]
    total=sum(values)
    check(total>0)
    scaled=[x*n/total for x in values]
    counts=[x//1 for x in scaled]
    remaining=n-sum(counts)
    check(0<=remaining<len(values))
    for i in sorted(range(len(values)),key=lambda i:counts[i]-scaled[i])[:remaining]:
        counts[i]+=1
    check(min(counts)>=0 and sum(counts)==n)
    return counts


def packet(cuts,h):
    check(len(cuts)==7 and all(0<=j<2*K for j in cuts) and cuts==sorted(cuts))
    check(len(h)==64 and max(h)<=U and min(h)>=0)
    return struct.pack("<71H",*cuts,*h)


def solve(left,right):
    arrays=[]
    for high,table in enumerate((left,right)):
        for row in table.values():
            scale=sum(row)
            norm=[x/scale for x in row]
            arrays.append([-x for x in norm]+[0,1] if high else norm+[-1,0])
    n=len(arrays[0])-2
    check(n==64 and len(arrays)==76)
    sol=linprog(np.array([0.0]*n+[1.,-1.]),A_ub=np.array(arrays),b_ub=np.zeros(len(arrays)),
                bounds=[(0,1)]*n+[(None,None)]*2,method="highs-ds",
                options=dict(primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9))
    check(sol.success)
    z=sol.x[:-2]
    check(-1e-7<=min(z)<=max(z)<=1.0000001)
    quantized=[min(U,max(0,round(float(x)*U))) for x in z]
    dual=-np.array(sol.ineqlin.marginals)
    parts=[]
    for offset,table in zip((0,len(left)),(left,right),strict=True):
        costs=rounded(dual[offset:offset+len(table)],W)
        parts.append({key:c for key,c in zip(table,costs,strict=True) if c})
    return quantized,parts


def mix(table,prices):
    check(set(prices)<=set(table) and min(prices.values())>0 and sum(prices.values())==W)
    return [sum(p*table[key][i] for key,p in prices.items()) for i in range(64)]


def point(table,h):
    result=[]
    for key,row in table.items():
        value=sum(x*y for x,y in zip(h,row,strict=True))
        result.append((Q(value,U*sum(row)),key))
    return result


def lower(x):
    return x.numerator*R//x.denominator


def report(left,right,h,dual):
    p,q=[mix(x,y) for x,y in zip((left,right),dual,strict=True)]
    check(sum(p)==sum(q))
    upper=Q(sum(max(0,y-x) for x,y in zip(p,q,strict=True)),sum(p))
    a,i=max(point(left,h))
    b,j=min(point(right,h))
    check(b-a<=upper and upper<=1)
    penalty=4*m.E
    return dict(least=[i,j],nominal=[lower(b-a),-lower(-upper)],
                separation=[lower(b-a-penalty),-lower(-upper-penalty)],
                rounding=-lower(b-a-upper),score=[-lower(-a-2*m.E),lower(b-2*m.E)])


def run(raw,source):
    start=t.start()
    files=identity()
    weights=c.verify_inputs(raw,source)
    cuts=partition(weights)
    categories=[collect(row,cuts) for row in weights]
    good,other=atoms(categories)
    vertices_=tuple(vertices(good,other,label) for label in (False,True))
    h,dual=solve(*vertices_)
    blob=packet(cuts,h)
    receipt=report(*vertices_,h,dual)
    check(files==identity() and len(blob)==142)
    return dict(files=files,scipy=__version__,byte_count=len(blob),packet=blob.hex(),grid=R,
                cuts=[x-K for x in cuts],score=h,dual=dual,weights=W,checksum=sha256(blob).hexdigest(),
                certificate=receipt),dict(total=t.elapsed(start))


if __name__=="__main__":
    result,clock=run(*(Path(z).read_bytes() for z in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
