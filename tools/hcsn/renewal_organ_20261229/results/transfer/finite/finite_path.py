"""Exact continuation of two raw moments, including zero-probability outcomes.
Input is a small trusted tuple of rationals as in the cited examples.
The output is a mathematical certificate for a fixed path, never an action."""
from fractions import Fraction as F
from math import comb
from itertools import product
from functools import reduce
from operator import mul

Z=(F(0),)
U=(F(1),)
def need(x):
    if not x:raise ArithmeticError('invariant')
def trim(x):
    a=list(x)
    while len(a)>1 and a[-1]==0:a.pop()
    return tuple(a) or Z
def plus(*xs):
    return trim(sum((p[i] for p in xs if i<len(p)),F()) for i in range(max(map(len,xs),default=1)))
def times(*xs):
    def conv(p,q):
        a=[F()]*(len(p)+len(q)-1)
        for i,x in enumerate(p):
            for j,y in enumerate(q):
                a[i+j]+=x*y
        return trim(a)
    return reduce(conv,xs,U)
def scale(a,p):return trim(a*x for x in p)
def at(p,t):
    v=F()
    for x in p[::-1]:v=v*t+x
    return v
def validate(s):
    b,k,u,h,c,r=(s[x]for x in ('belief','kernel','belief_direction','kernel_direction','critics','feasible_radius'))
    n=len(b);y=len(c)
    need(1<=n<=4 and 1<=y<=4 and type(r)is F and 0<r<=1)
    def box(a,m):
        need(type(a)is tuple and len(a)==len(m) and all(len(t)==n and all(len(v)==m[i]for v in t)for i,t in enumerate(a)))
    box(k,[y]*n);box(h,[y]*n);box(c,[n]*y)
    need(all(type(x)is F and -4<=x<=0 for z in c for row in z for x in row))
    def endpoints(p,q):
        need(len(p)==len(q) and sum(p)==1 and sum(q)==0)
        need(all(type(a)is F and type(d)is F and a>=0 and a+r*d>=0 for a,d in zip(p,q)))
    endpoints(b,u)
    for a,d in zip(k,h):endpoints(sum(a,()),sum(d,()))
    return b,k,u,h,c,r
def branch(s):
    b,k,u,h,c,r=validate(s)
    n=len(b)
    for y,C in enumerate(c):
        m=[plus(*(times((b[i],u[i]),(k[i][j][y],h[i][j][y]))for i in range(n))) for j in range(n)]
        q=plus(*m)
        if q==Z:
            need(all(a==Z for a in m))
            yield None,U,Z,Z
            continue
        e=next(i for i,a in enumerate(q)if a)
        need(q[e]>0 and all(not any(a[:e])for a in m))
        a=q[e:]
        m=[trim(x[e:]) for x in m]
        p=plus(*(scale(C[i][j],times(m[i],m[j]))for i,j in product(range(n),repeat=2)))
        t=(F(),)*e+(F(1),)
        yield e,times(a,a,a),times(t,p,a,a),times(t,p,p)
def combine(s):
    D=U;A=B=Z;orders=[]
    for e,c,x,y in branch(s):
        A=plus(times(A,c),times(x,D));B=plus(times(B,c),times(y,D))
        D=times(c,D)
        orders.append(e)
    need(D[0]>0)
    return D,A,B,orders,s['feasible_radius']
def series(p,q,n=3):
    need(q[0]!=0)
    a=[]
    for k in range(n):
        z=p[k]if k<len(p)else F()
        a.append((z-sum(q[j]*a[k-j]for j in range(1,min(k+1,len(q)))))/q[0])
    return tuple(a)
def exact_sign(a,b,c):
    # Sign of a + b sqrt(c) with rational c>=0, including exact cancellation.
    need(c>=0)
    if not c or not b:return int(a>0)-int(a<0)
    if b<0:return -exact_sign(-a,-b,c)
    if a>=0:return 1
    z=b*b*c-a*a
    return int(z>0)-int(z<0)
def bernstein(p,n,r):
    x=[v*r**k/comb(n,k) for k,v in enumerate(p)]
    return [sum(x[k]*comb(i,k)for k in range(min(len(x),i+1)))for i in range(n+1)]
def direction(p,b,c):
    # Skip all zero low powers in the ordered field; do not rely on irrationality.
    n=max(len(p),len(b))
    p=p+Z*(n-len(p));b=b+Z*(n-len(b))
    for k in range(n):
        s=exact_sign(p[k],b[k],c)
        if s:return k,s,p[k:],b[k:]
    return None,0,Z,Z
def interval(p,b,c,r):
    n=max(len(p),len(b))-1
    v=[exact_sign(x,y,c)for x,y in zip(bernstein(p,n,r),bernstein(b,n,r))]
    return min(v)>0
def certificate(model,r,beta=F(1,4),fee=Z,limit=24):
    # Compare with value at t=0. Only the change in fee matters.
    D,A,B,_,Rmax=model
    need(type(r)is F and type(beta)is F and 0<r<=Rmax and 0<=beta<=F(1,4) and fee[0]==0 and all(type(x)is F for x in fee))
    DD=times(D,D)
    V=plus(times(B,D),scale(-1,times(A,A)))
    C=1+V[0]/DD[0]
    need(C>=1)
    T=plus(A,scale(-A[0]/D[0],D),scale(-1,times(fee,D)))
    if not beta:
        j,s,p,b=direction(T,Z,C);extra=False
    else:
        P=plus(times(T,T),scale(beta**2,plus(scale(C-1,DD),scale(-1,V))))
        R=scale(2*beta,times(T,D))
        j,s,p,b=direction(P,R,C);extra=True
    for cut in range(limit+1):
        if interval(D,Z,C,r) and (not extra or interval(T,scale(beta,D),C,r)):
            if not s or interval(scale(s,p),scale(s,b),C,r):
                return {'sign':s,'order':j,'halves':cut,'radius':str(r)}
        r/=2
    return None
