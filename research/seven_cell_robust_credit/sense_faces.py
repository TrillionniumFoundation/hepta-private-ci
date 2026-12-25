"""Exact optimization of signed acquisition margins on a square, including lower-dimensional ties."""
from fractions import Fraction as F
from itertools import combinations
from math import gcd
from pathlib import Path
import json
import sys

import numpy as np

from sense_bound import observations
from sense_fit import COHORT
from sense_prepare import HERE,check,digest,pin


def cells(lines):
    """All faces in the closed unit square, via lexicographic perturbations at vertices."""
    walls=[(0,1,0),(1,-1,0),(0,0,1),(1,0,-1)]
    planes=[(g,p,d) for g,p,d,_ in lines]+walls
    vertices=set()
    for (g,p,d),(h,a,b) in combinations(planes,2):
        z=p*b-a*d
        if not z:
            continue
        x=d*h-b*g
        y=a*g-p*h
        if z<0:
            x,y,z=-x,-y,-z
        if 0<=x<=z and 0<=y<=z:
            k=gcd(x,y,z)
            vertices.add((x//k,y//k,z//k))
    check(len(vertices)>=4,"box corners")
    for x,y,z in sorted(vertices):
        yield x,y,z
        # Sample the line itself and the two open sectors next to each ray.
        for g,p,d in planes:
            if g*z+p*x+d*y or p==d==0:
                continue
            s=2+2*max((abs(a)+abs(b))*(abs(p)+abs(d)) for _,a,b in planes)
            for u,v in ((d,-p),(-d,p)):
                for r in (-1,0,1):
                    m=x*s*s+u*s+r*p
                    n=y*s*s+v*s+r*d
                    t=z*s*s
                    if 0<=m<=t and 0<=n<=t:
                        yield m,n,t


def exact(data,low,high,cutoff=4,depth=19):
    raw=data.tolist()
    g,p,d,w=data[:,:4].T
    check(low in (-1,0) and high==1 and len(data)<=59178,"extent")
    check(max(abs(int(data.min())),abs(int(data.max())))<2**30 and 0<=depth<=24,"integer range")
    count={"small":0,"pruned":0,"points":0,"largest":0,"calls":0,"depth":0}
    best=-10**18
    witness=None
    def try_one(total,x,y,z):
        nonlocal best,witness
        if total>best:
            best=total
            k=gcd(x,y,z)
            witness=(x//k,y//k,z//k)
    for a,b in ((0,0),(0,5),(-4,-1),(1,-1),(0,-1),(-2,-4)):
        if low*64<=a and low*64<=b:
            try_one(int(w[64*g+p*a+d*b>0].sum()),a,b,64)
    width=high-low
    def walk(index,fixed,i,j,scale,k):
        count["calls"]+=1
        count["depth"]=max(count["depth"],k)
        a,b,c=p[index],d[index],w[index]
        h=scale*g[index]+i*a+j*b
        left=h+width*(np.minimum(a,0)+np.minimum(b,0))
        right=h+width*(np.maximum(a,0)+np.maximum(b,0))
        center=2*h+width*(a+b)
        mid=fixed+int(c[center>0].sum())
        try_one(mid,2*i+width,2*j+width,2*scale)
        uncertain=(left<=0)&(right>0)
        fixed+=int(c[left>0].sum())
        ceiling=fixed+int(np.maximum(c[uncertain],0).sum())
        if ceiling<=best:
            count["pruned"]+=1
            return
        remaining=index[uncertain]
        if len(remaining)<=cutoff or k==depth:
            count["small"]+=1
            count["largest"]=max(count["largest"],len(remaining))
            lines=[(scale*u+i*v+j*r,width*v,width*r,s) for q in remaining for u,v,r,s,*_ in (raw[q],)]
            for x,y,z in cells(lines):
                count["points"]+=1
                total=fixed+sum(s for u,v,r,s in lines if u*z+v*x+r*y>0)
                try_one(total,i*z+width*x,j*z+width*y,scale*z)
                if best>=ceiling:
                    break
        else:
            # Visit the most promising sub-box first. Scores never guide pruning alone.
            h,a,b,c=h[uncertain],a[uncertain],b[uncertain],c[uncertain]
            priority=[]
            for u in (0,width):
                for v in (0,width):
                    priority.append((int(c[4*h+(2*u+width)*a+(2*v+width)*b>0].sum()),u,v))
            for _,u,v in sorted(priority,reverse=True):
                walk(remaining,fixed,2*i+u,2*j+v,2*scale,k+1)
    walk(np.arange(len(data)),0,low,low,1,0)
    x,y,z=witness
    check(low*z<=x<=high*z and low*z<=y<=high*z and z>0,"feasible")
    orders=bytes(int(u*z+v*x+r*y>0) for u,v,r,*_ in raw)
    check(best==sum(row[3] for row,bit in zip(raw,orders,strict=True) if bit),"attained")
    return dict(net=best,always=int(w.sum()),orders=sum(orders),digest=pin(orders),
                at=[str(F(x,z)),str(F(y,z))],work=count)


def tests():
    # A single vertex with the strict zero tie, a segment, isolated corners,
    # coincident/opposite walls and a narrow open triangle.
    cases=[
      ([(0,1,0,-1),(0,-1,0,-1),(0,0,1,-1),(0,0,-1,-1)],0),
      ([(-1,2,0,-1),(1,-2,0,-1),(0,1,0,7)],7),
      ([(-2,1,1,8),(2,-1,-1,-9)],0),
      ([(0,1,0,3),(0,-2,0,3),(0,8,0,5)],8),
      ([(-500,1001,0,1),(-500,0,1001,1),(1,-1,-1,1)],3)]
    for ar,expected in cases:
        data=np.array(ar,dtype=np.int64)
        for cutoff,depth in ((16,0),(1,8)):
            check(exact(data,-1,1,cutoff,depth)["net"]==expected,"tie")
    return len(cases)*2


def run(train,work,test):
    comparison=json.loads((HERE/"sense_bound.json").read_bytes())
    check(digest(HERE/"sense_bound.py")==comparison["source"],"data")
    rows,unique,_=observations(train,work,test)
    check(int(rows[:,3].sum())==comparison["original"]["goal"]+1,"fees")
    clean=rows.reshape(-1,14,5)[unique].reshape(-1,5)
    groups=[exact(rows[a*14:b*14],-1,1) for a,b in zip(COHORT,COHORT[1:])]
    return dict(unit=exact(rows,0,1),wide=exact(rows,-1,1),dedup=exact(clean,-1,1),
                groups=groups,sum_separate=sum(g["net"] for g in groups),
                tests=tests(),source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
