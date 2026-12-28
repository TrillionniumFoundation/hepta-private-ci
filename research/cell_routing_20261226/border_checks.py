"""Byte-for-byte differential checks, independent refits, and rejection boundaries."""
from dataclasses import replace
from hashlib import sha256
from struct import pack
import sys

import numpy as np

from border_growth import Border,Extend,LIMIT,LOW,PIVOT,reference
from massive_panel import body,require


def prepare(x,y,penalty):
    d=x.shape[1]
    a=x.T@x+np.eye(d)*penalty
    p=np.linalg.solve(a,np.eye(d))
    w=np.linalg.solve(a,x.T@y)
    return np.column_stack((w,.5*(p+p.T)))


def frame(x,z,y,penalty,old):
    return Border(x.shape[1],y.shape[1],float(z@z+penalty),tuple(x.T@z),
                  tuple(z@y),tuple(map(tuple,old)))


def audit(image):
    tool=Extend(image)
    outputs=sha256()
    rng=np.random.default_rng(5282804)
    tested=0
    worst=dict(coef=0.,inverse=0.,predict=0.,gradient=0.)
    def differential(f,rc=0):
        answer=tool(f)
        require(answer==reference(f) and answer[0]==rc,"scalar mismatch")
        return answer[1]
    def compare(x,z,y,p,old):
        nonlocal tested
        f=frame(x,z,y,p,old)
        raw=differential(f)
        outputs.update(raw)
        new=np.array(f.parse(raw))
        k=y.shape[1]
        inv=new[:,k:]
        require(inv.tobytes()==inv.T.tobytes(),"inverse symmetry")
        full=np.column_stack((x,z))
        expected=prepare(full,y,p)
        w=new[:,:k]
        def gap(key,a):
            v=float(np.max(np.abs(a)))
            require(v<1.e-8,"refit deviation")
            worst[key]=max(v,worst[key])
        gap("coef",w-expected[:,:k])
        gap("inverse",inv-expected[:,k:])
        gap("predict",full@(w-expected[:,:k]))
        gap("gradient",full.T@(full@w-y)+p*w)
        tested+=1
        return new

    for d,k in [(1,1),(96,64),(96,1),(1,64),(64,60),(2,2),(16,15),(31,3)]:
        for mode in range(5):
            n=2*d+11
            x=rng.uniform(-1.,1.,(n,d))
            y=rng.uniform(-.25,.25,(n,k))
            z=(rng.uniform(-1.,1.,n) if mode==0 else x[:,0] if mode==1 else
               np.zeros(n) if mode==2 else -x[:,-1] if mode==3 else x.mean(1))
            p=1.5
            compare(x,z,y,p,prepare(x,y,p))
    for j in range(120):
        d=int(rng.integers(1,14))
        k=int(rng.integers(1,9))
        n=int(rng.integers(1,22))
        p=(1.,.5,2.,4.)[j%4]
        x=rng.uniform(-1.,1.,(n,d))
        z=rng.uniform(-1.,1.,n)
        y=rng.uniform(-1.,1.,(n,k))
        compare(x,z,y,p,prepare(x,y,p))
    independent=tested
    for j in range(4):
        x=np.ones((65,1))
        y=np.eye(8)[rng.integers(0,8,len(x))]
        w=prepare(x,y,1.)
        for step in range(24):
            z=rng.uniform(-1.,1.,len(x)) if step%6 else x[:,0]
            w=compare(x,z,y,1.,w)
            x=np.column_stack((x,z))

    f=Border(2,1,1.,(0.,0.),(0.,),((1.,1.,0.),(0.,0.,1.)))
    data=f.input()
    m,n=f.capacities()
    count=0
    def rejected(raw,o=m,w=n,rc=1):
        nonlocal count
        require(tool.invoke(raw,o,w)==(rc,None),"rejection")
        count+=1
    for i in range(len(data)):
        rejected(data[:i])
    rejected(data+b"x")
    for i in range(m):
        rejected(data,i,n)
    for i in range(n):
        rejected(data,m,i)
    require(tool.invoke(data,m+16,n+16,m)==reference(f),"extra capacity")
    shape=count
    for d,k in [(0,1),(1,0),(97,1),(1,65),((1<<64)-1,1),(1,(1<<64)-1)]:
        rejected(pack("<QQd",d,k,1.),rc=2)
    for i in range(16,len(data),8):
        for b in [float("nan"),float("inf"),-float("inf"),2*LIMIT,-2*LIMIT,LOW/2,-LOW/2]:
            rejected(data[:i]+pack("<d",b)+data[i+8:],rc=2)
    differential(replace(f,rows=((1.,1.,0.),(0.,1.,1.))),2)
    for t in [0.,-1.,PIVOT/2]:
        differential(replace(f,t=t),3)
    differential(replace(f,t=PIVOT))
    differential(replace(f,c=(1.,0.)),3)
    differential(replace(f,b=(LIMIT,),t=PIVOT),3)
    differential(replace(f,b=(LOW,),t=2.),3)
    differential(replace(f,t=LIMIT))
    # P is an external precondition. A positive Schur pivot alone is insufficient.
    indefinite=replace(f,rows=((1.,-1.,0.),(0.,0.,1.)))
    differential(indefinite)
    return dict(image=tool.image,independent=independent,chain=tested-independent,
                output_digest=outputs.hexdigest(),maxima=worst,short_or_long=shape,
                malformed=count-shape+1,numerical=6,exact_boundaries=2,extra_capacity=True,
                accepted_indefinite_control=True)


if __name__=="__main__":
    sys.stdout.buffer.write(body(audit(sys.argv[1]))+b"\n")
