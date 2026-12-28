"""Exact Python integer oracle, floating comparison, and malformed calls."""
from dataclasses import replace
from hashlib import sha256
from struct import pack
import sys

import numpy as np

from border_checks import prepare
from border_precise import Fast22,Fast26,Fixed,Frame,Q,divide,encode,scalar
import fixed_checks
from massive_panel import body,require


def audit(image,fast):
    tool=Fixed(image)
    unroll=Fast26(fast)
    rng=np.random.default_rng(5282822)
    dig=sha256()
    count=[0]*4
    worst=dict(coef=0.,inverse=0.,predict=0.,residual=0.)

    def raw(data,n,m,rc,want=None):
        code,answer=tool.invoke(data,n,m)
        require((code,answer)==(rc,want)==unroll.invoke(data,n,m),"wire result")
        count[code]+=1
        if not code:
            dig.update(answer)
        return answer

    def check(f,rc=0):
        actual,b=scalar(f)
        require(rc==actual,"unexpected scalar code")
        return raw(f.input(),*f.capacities(),rc,b)

    def add(x,z,y,old):
        d,k=x.shape[1],y.shape[1]
        encoded=encode(x,z,y,old)
        f=Frame.decode(encoded)
        require(f.input()==encoded,"round trip")
        state=f.parse(check(f))
        design=np.column_stack((x,z))
        w=state[:,:k]
        p=state[:,k:]
        require(np.array_equal(p,p.T),"symmetry")
        dense=prepare(design,y,1.)
        for name,error in [("coef",w-dense[:,:k]),("inverse",p-dense[:,k:]),
                           ("predict",design@(w-dense[:,:k])),
                           ("residual",design.T@(design@w-y)+w)]:
            value=float(np.abs(error).max())
            require(np.isfinite(value) and value<.01,"accuracy "+name)
            worst[name]=max(value,worst[name])
        return design,state

    for i in range(200):
        n=int(rng.integers(25,161))
        d,k=(24,16) if i==0 else (int(rng.integers(1,25)),int(rng.integers(1,17)))
        x=rng.uniform(-.6,.6,(n,d))
        z=[x[:,0],-x[:,0],np.zeros(n),rng.uniform(-.6,.6,n)][min(i,3)]
        y=rng.uniform(-.9,.9,(n,k))
        add(x,z,y,prepare(x,y,1.))
    for k in (1,2,7,13,16):
        x=np.ones((144,1))
        y=rng.uniform(-.9,.9,(144,k))
        state=prepare(x,y,1.)
        for _ in range(24):
            x,state=add(x,rng.uniform(-.5,.5,len(x)),y,state)
    f=Frame(2,1,Q,(0,0),(0,),((0,Q,0),(0,0,Q)))
    n,m=f.capacities()
    data=f.input()
    for i in range(len(data)):
        raw(data[:i],n,m,1)
    raw(data+b"a",n,m,1)
    for j in range(n):
        raw(data,j,m,1)
    for j in range(m):
        raw(data,n,j,1)
    for d,k in ((0,1),(1,0),(25,1),(1,17),(2**64-1,1),(1,2**64-1)):
        raw(pack("<QQq",d,k,Q),n,m,2)
    for i in range(16,len(data),8):
        lim=(256 if i<40 else 128 if i<48 else 2)*Q
        for x in (lim+1,-lim-1,2**63-1,-2**63):
            raw(data[:i]+pack("<q",x)+data[i+8:],n,m,2)
    check(replace(f,rows=((0,Q,1),(0,0,Q))),2)
    for t in (3*Q//4-1,0,-1,-256*Q):
        check(replace(f,t=t),3)
    check(replace(f,t=3*Q//4))
    check(replace(f,t=256*Q))
    check(replace(f,b=(-128*Q,)),3)
    check(replace(f,c=(2*Q+1,0),t=25*Q),3)
    check(replace(f,c=(2*Q,0),t=22*Q))
    check(replace(f,c=(256*Q,1)),2)
    check(replace(f,c=(127*Q,-129*Q),t=Q,rows=((0,0,0),(0,0,0))))
    check(replace(f,c=(256*Q,0),b=(128*Q,),t=3*Q//4,
                  rows=((-2*Q,0,0),(0,0,0))),3)
    check(replace(f,c=(256*Q,0),b=(128*Q,),t=3*Q//4,
                  rows=((-2*Q,0,Q//128),(0,Q//128,0))),3)
    for z in (-3,-1,1,3):
        tie=replace(f,t=2*Q,b=(z,))
        out=tie.parse(check(tie))
        require(out[-1,0]*Q==divide(z,2),"signed tie")
    # Valid magnitude and symmetry do not imply a positive-definite prior.
    check(replace(f,rows=((0,-Q,0),(0,0,Q))))
    return dict(image=tool.image,unrolled=unroll.image,counts=count,independent=200,successive=120,
                max_error=worst,valid_digest=dig.hexdigest(),accepts_indefinite_prior=True)


if __name__=="__main__":
    core=audit(*sys.argv[1:3])
    # The old test enumerator reads Fixed from its module globals.
    previous=fixed_checks.Fixed
    try:
        fixed_checks.Fixed=Fast22
        other=fixed_checks.audit(sys.argv[3])
    finally:
        fixed_checks.Fixed=previous
    require(other["valid_digest"]=="6750f4739b2e4310d6a2cd6bc377d564bd324c06218e172cb7260f7e73448fb2","Q22")
    sys.stdout.buffer.write(body(dict(q26=core,fast22=other))+b"\n")
