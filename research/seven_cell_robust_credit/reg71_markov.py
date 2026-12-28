"""Certify all sign transitions for finite, stationary symmetric Markov sources."""
from math import comb,lcm
import json
from pathlib import Path
import sys

from lineage_source import check,wire

N=19
DEPTH=40
DEN=2**DEPTH
C=[comb(N,k) for k in range(N+1)]
M=lcm(*C)


def evaluate(z,a,b=DEN):
    return sum(s*a**i*(b-a)**(N-i) for i,s in enumerate(z))


def isolate(z):
    # Bernstein coefficients scaled to integers. Subdivide with the midpoint triangle.
    stack=[(0,DEN,[v*M//c for v,c in zip(z,C,strict=True)])]
    boxes=[]
    excluded=0
    while stack:
        l,h,w=stack.pop()
        check(w[0]*w[-1]!=0)
        seq=[v>0 for v in w if v]
        variations=sum(i!=j for i,j in zip(seq,seq[1:]))
        if not variations:
            excluded+=1
            continue
        if h-l==1:
            check(variations==1 and evaluate(z,l)*evaluate(z,h)<0)
            boxes.append([l,h])
            continue
        a,b=[],[]
        for j in range(N+1):
            a.append(w[0]<<(N-j))
            b.append(w[-1]<<(N-j))
            w=[i+j for i,j in zip(w,w[1:])]
        mid=(l+h)//2
        stack.extend([(mid,h,b[::-1]),(l,mid,a)])
    return dict(boxes=boxes,excluded=excluded,terms=z)


def run(cpu,cloud):
    check(cpu==cloud["report"] and "T4" in cloud["device"])
    check(cpu["states"]==2**20 and cpu["h"]==20)
    sums=cpu["switches"]
    check([row[0] for row in sums]==[2*x for x in C])
    check(cpu["total"]==[sum(col) for col in list(zip(*sums,strict=True))[1:]])
    names=cpu["methods"][1:]
    roots={}
    for name,i in zip(names,range(2,7),strict=True):
        z=[row[1]-row[i] for row in sums]
        check(evaluate(z,1,2)==cpu["total"][0]-cpu["total"][i-1])
        roots[name]=isolate(z)
    boundaries=sorted((l,h,n) for n,q in roots.items() for l,h in q["boxes"])
    check(all(a[1]<b[0] for a,b in zip(boundaries,boundaries[1:])))
    regions=[]
    left=0
    for low,high,name in [*boundaries,(DEN,DEN,None)]:
        probe=(left+low)//2
        signs={key:evaluate(q["terms"],probe)>0 for key,q in roots.items()}
        check(all((evaluate(q["terms"],v)>0)==signs[key] for key,q in roots.items()
                  for v in (left,low)))
        regions.append(dict(low=left,high=low,loses=[key for key,val in signs.items() if val],
                            next_tie=name))
        left=high
    return dict(den=DEN,root=roots,regions=regions,sha256=cpu["score_sha256"])


if __name__=="__main__":
    p=Path(__file__).resolve().parent
    cpu=json.loads((p/"reg71_check.json").read_bytes())
    gpu=json.loads((p/"reg71_gpu.json").read_bytes())
    sys.stdout.buffer.write(wire(run(cpu,gpu)))
