"""Independent scalar replay, ungrouped comparison, capacity and canonical-order checks."""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from random import Random
from struct import pack
import sys

from context_edit import Edit,Editor,loss
from context_histogram import CAP,Histogram,NativeHistogram,pack_counts,reference,valid
from context_reference import Context
from context_checks import Full
from massive_panel import body,require


def suite(hist,plain,bp):
    rng=Random(52827361)
    result=Counter()
    fp=sha256()
    peak=0.
    drift=0.
    def verify(f,status):
        expected=reference(f)
        require(expected[0]==status,"expected status")
        require(hist(f)==expected,"native weighted sweep")
        n,m=f.capacities()
        require(hist.invoke(f.input(),n+3,m+1,n)==expected,"padding")
        fp.update(pack("<2Q",status,len(f.input()))+f.input()+(expected[1] or b""))
        result["valid" if status==0 else "domain" if status==2 else "shape"]+=1
        return expected[1]
    for i in range(108):
        v=rng.choice((2,3,4,6,8,16,28,64))
        d=rng.choice((1,2,4,8,16))
        w=tuple(rng.uniform(-.3,.3) for _ in range(v*d*3))
        cells=[(rng.randrange(v),rng.randrange(v)) for _ in range(rng.randrange(1,11))]
        xs=tuple((*rng.choice(cells),rng.randrange(v)) for _ in range(rng.randrange(1,60)))
        rows=pack_counts(v,xs)
        require(valid(v,rows) and rows==pack_counts(v,reversed(xs)),"counts")
        f=Histogram(v,d,w,rows,9,cells[0])
        raw=verify(f,0)
        weights,tokens=f.parse(raw)
        require(bp(Context(v,d,weights,(),9,cells[0]))==(0,raw),"cold")
        g=Edit(v,d,w,xs,9,cells[0])
        code,b=plain(g)
        require(code==0,"expanded")
        other,full=g.parse(b)
        peak=max(peak,max(abs(x-y) for x,y in zip(weights,other,strict=True)))
        drift=max(drift,abs(loss(g,weights)-loss(g,other))/(1+loss(g,w)))
        result["exact_decode"]+=int(tokens==full)
        require(loss(g,weights)<=loss(g,w)+1.e-10,"objective")
    weights=(.25,-.25,.125,-.125,.125,.25)
    f=Histogram(2,1,weights,((0,0,3,(2,1)),(0,1,5,(0,5))),8,(1,0))
    verify(f,0)
    verify(replace(f,lessons=()),0)
    verify(replace(f,lessons=((0,0,CAP,(CAP-1,1)),)),0)
    for bits in (0.,-0.,5.e-324,2.**-510,2.**-28,1.,-1.,4.):
        verify(replace(f,weights=(bits,-bits,.2,-.9,bits,.5)),0)
    a,b=f.lessons
    for rows in ((b,a),(a,a),((0,0,0,(0,0)),),((0,0,1,(1,1)),),
                 ((0,0,7,(1,5)),),((0,0,CAP+1,(CAP,1)),),
                 ((0,0,1,(2**64-1,2)),),(a,(1,1,CAP,(CAP,0))),
                 ((0,2,1,(0,1)),),((2,0,1,(0,1)),)):
        verify(replace(f,lessons=rows),2)
    for k,x in (("steps",1025),("v",1),("v",65),("d",0),("d",17),("prompt",(2,0)),
                ("prompt",(0,2)),("weights",(float("inf"),)*6),("weights",(float("nan"),)*6)):
        verify(replace(f,**{k:x}),2)
    full=((0,)*63+(1,))
    many=tuple((a,b,1,full) for a in range(64) for b in range(64))
    verify(Histogram(64,16,(0.,)*3072,many),1)
    verify(Histogram(64,1,(0.,)*192,many,1),0)
    verify(Histogram(64,16,(.05,)*3072,(),1024),0)
    raw=f.input()
    n,m=f.capacities()
    for data,o,r in [(raw[:i],n,m) for i in range(len(raw))]+[(raw+b"x",n,m),(raw,n-1,m),(raw,n,m-1)]:
        require(hist.invoke(data,o,r)==(1,None),"frame")
        result["capacity"]+=1
    return dict(cases=dict(result),transcript=fp.hexdigest(),max_weight_delta=peak,
                max_relative_objective_delta=drift)


if __name__=="__main__":
    doc=suite(NativeHistogram(sys.argv[1]),Editor(sys.argv[2]),Full(sys.argv[3]))
    sys.stdout.buffer.write(body(doc)+b"\n")
