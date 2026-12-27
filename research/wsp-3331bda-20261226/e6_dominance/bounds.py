"""Exact finite-support return and decision-count inequalities."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import chain
RADII=(F(0),F(1,100),F(1,20))

def dist(pairs):
    d=defaultdict(F)
    for (r,n),p in pairs:
        assert isinstance(p,F) and p>=0 and isinstance(r,F) and isinstance(n,int)
        if p:d[r,n]+=p
    assert sum(d.values())==1
    return tuple(sorted(d.items()))
def mix(rows):
    return dist((x,w*p) for w,d in rows for x,p in d)
def tv(a,b):
    delta=defaultdict(F)
    for k,p in a:delta[k]+=p
    for k,p in b:delta[k]-=p
    return sum(map(abs,delta.values()))/2
def expect(d,fn):
    return sum(p*fn(*k) for k,p in d)
def mean(d):
    return expect(d,lambda r,n:r)
def calls(d):
    return expect(d,lambda r,n:n)
def tail(d):
    left=F(1,20)
    v=F(0)
    for (r,n),p in d:
        m=min(left,p)
        v-=20*r*m
        left-=m
        if not left:break
    assert not left
    return v
def utility(d):
    return mean(d)-tail(d)/4-calls(d)/100
def fosd(b,a):
    rows=defaultdict(F)
    for (r,n),p in b:rows[r]+=p
    for (r,n),p in a:rows[r]-=p
    acc=F(0)
    for r in sorted(rows):
        acc+=rows[r]
        if acc<0:return False
    assert acc==0
    return mean(a)>mean(b)
@lru_cache(maxsize=262144)
def value(x,t):
    r,n=x
    return r-F(n,100)-5*max(-r-t,0)
def extremal(d,t,radii,sign):
    # Minimize sign * value. Move a packet at a time off the best atoms.
    z=sorted(((sign*value(x,t),p) for x,p in d),reverse=True)
    lo=z[-1][0]
    avg=sum(v*p for v,p in z)
    out={}
    used=F(0)
    for radius in radii:
        assert used<=radius<=1
        while used<radius and z[0][0]>lo:
            v,p=z[0]
            m=min(p,radius-used)
            used+=m
            avg-=m*(v-lo)
            if p==m:z.pop(0)
            else:z[0]=(v,p-m)
        out[radius]=avg
    return out
def terms(b,a,radii=RADII):
    """Signed advantage over b. Exact min over t and two marginal TV balls."""
    knots=sorted({-k[0] for k,p in chain(b,a)})
    best={}
    for t in knots:
        lo=extremal(a,t,radii,1)
        hi=extremal(b,t,radii,-1)
        for u in radii:
            z=lo[u]+hi[u]
            if u not in best or z<best[u][0]:best[u]=(z,t)
    return best
def check(d0,d1):
    g=terms(d0,d1)
    h=[g[t][0] for t in RADII]
    assert h[0]>=h[1]>=h[2] and h[0]<=utility(d1)-utility(d0)
    f=fosd(d0,d1)
    if f:
        assert h[0]>=mean(d1)-mean(d0)+(calls(d0)-calls(d1))/100
    return dict(fosd=f,lower=tuple(h),mean=mean(d1)-mean(d0),calls=calls(d0)-calls(d1))
