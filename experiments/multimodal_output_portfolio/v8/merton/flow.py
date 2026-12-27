"""Continuous share control with regime changes. Integer residual bounds for a piecewise law."""
from functools import lru_cache
from itertools import combinations
import json
import math
import numpy as np

# All model coefficients below are divided by 100. Unit risk aversion.
RET=((25,11,13,18),(6,34,13,16),(14,7,25,33))
RATES=((0,24,10),(18,0,9),(8,20,0))
JUMP=(((0,0,0,0),(38,-8,6,10),(10,9,4,-4)),
      ((-5,4,7,9),(0,0,0,0),(3,4,14,-3)),
      ((-3,8,4,7),(12,-7,13,30),(0,0,0,0)))
DIAG=((16,25,28,32),(22,31,25,24),(20,19,32,30))
FACTOR=((2,-1,0,1),(-1,1,2,1),(0,2,1,-2))
COV=tuple(tuple(tuple(FACTOR[s][i]*FACTOR[s][j]+int(i==j)*DIAG[s][i]
              for j in range(4)) for i in range(4)) for s in range(3))
U=10**13
S=10**8
FLOOR=(S//20,)*4
START=(11*U//10,19*U//10,13*U//10)
DEN=200*S*S


@lru_cache(None)
def faces(s):
    ops=[]
    q=np.array(COV[s],float)
    floor=np.array(FLOOR)/S
    for k in range(1,5):
        for ids in combinations(range(4),k):
            ids=np.array(ids)
            inv=np.linalg.inv(q[ids[:,None],ids])
            v=inv.sum(1)
            normal=v/v.sum()
            response=inv-np.outer(normal,v)
            b=floor.copy()
            b[ids]+=(1-floor.sum())*normal-response@(q@floor)[ids]
            A=np.zeros((4,4))
            A[ids[:,None],ids]=response
            ops.append((b,A))
    return np.array([b for b,A in ops]),np.array([A for b,A in ops])


def shares(s,u):
    price=np.asarray(RET[s])-np.array(u)@np.array(JUMP[s])/u[s]
    b,A=faces(s)
    allp=b+A@price
    p=allp[(allp>=np.array(FLOOR)/S-1.e-10).all(1)]
    values=.5*((p@np.array(COV[s]))*p).sum(1)-p@price
    action=p[values.argmin()]
    a=[max(l,round(float(w)*S)) for w,l in zip(action,FLOOR)]
    a[max(range(4),key=a.__getitem__)]+=S-sum(a)
    return tuple(a)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


@lru_cache(maxsize=12000)
def row(s,a):
    assert len(a)==4 and sum(a)==S and all(x>=y for x,y in zip(a,FLOOR))
    q=tuple(dot(v,a) for v in COV[s])
    m=[2*S*(S*r+dot(j,a)) for r,j in zip(RATES[s],JUMP[s])]
    assert min(m)>=0 and m[s]==0
    m[s]=dot(q,a)-2*S*(dot(RET[s],a)+S*sum(RATES[s]))
    grad=tuple(tuple(2*S*(j[i] if k!=s else -RET[s][i])+2*q[i]*int(k==s)
           for k,j in enumerate(JUMP[s])) for i in range(4))
    return tuple(m),grad


def bound(s,u,a,side,free):
    m,grad=row(s,a)
    raw=dot(m,u)
    if side<0 and free:
        g=[dot(x,u) for x in grad]
        raw+=dot(g,FLOOR)+(S-sum(FLOOR))*min(g)-dot(g,a)
    return raw


def ceildiv(x,n):
    return -((-x)//n)


def advance(u,actions,n,side,free):
    scale=DEN*n
    def rhs(x):
        return [bound(s,x,a,side,free) for s,a in enumerate(actions)]
    b=rhs(u)
    # Same safety allowance in all three coordinates. Iterate until endpoints pass.
    slack=0
    for _ in range(8):
        if side<0:
            v=tuple(x+y//scale-slack for x,y in zip(u,b))
        else:
            v=tuple(x+ceildiv(y,scale)+slack for x,y in zip(u,b))
        assert min(v)>0
        gap=max(side*(z-(y-x)*scale) for x,y,z in zip(u,v,rhs(v)))
        if gap<=0:
            return v
        slack+=ceildiv(gap,scale)
    raise ArithmeticError('unverified endpoint')


def compute(n,fixed=None):
    lo=hi=START
    actions={}
    for j in range(n):
        mid=[x+y for x,y in zip(lo,hi)]
        a=fixed or tuple(shares(s,mid) for s in range(3))
        if j in (0,n//2,n-1):
            actions[j]=a
        lo=advance(lo,a,n,-1,fixed is None)
        hi=advance(hi,a,n,1,fixed is None)
        assert all(x<=y for x,y in zip(lo,hi))
    return dict(low=lo,high=hi,actions=actions)


def run():
    assert all(x>0 for d in DIAG for x in d)
    for s in range(3):
        for j,r in enumerate(RATES[s]):
            v=JUMP[s][j]
            assert r>=0
            if r==0:
                assert not any(v)
            else:
                # min over a_i >= .05, sum(a) = 1, in units of 1/20
                assert 20*r+sum(v)+16*min(v)>0
    myopic=tuple(shares(s,[U,U,U]) for s in range(3))
    terminal=tuple(shares(s,START) for s in range(3))
    equal=((S//4,)*4,)*3
    cases={'optimal':None,'uniform':equal,'myopic':myopic,'frozen_terminal':terminal}
    results={k:compute(4096,x) for k,x in cases.items()}
    grid=[compute(n) for n in (64,256,1024)]
    return dict(value_scale=U,share_scale=S,steps=4096,grid=grid,results=results)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    print(json.dumps(run(),indent=2))
