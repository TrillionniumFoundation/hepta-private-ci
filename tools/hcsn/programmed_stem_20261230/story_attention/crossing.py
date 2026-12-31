"""An exact-real observability zero for the original B-only HCSN head, with rational sign enclosures."""
from fractions import Fraction as F
from math import factorial,log1p
import json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from controls import need,bank

SCALE=1<<160
class I:
    def __init__(self,a,b=None):
        if b is None:b=a
        need(type(a) in (int,F) and type(b) in (int,F) and a<=b)
        self.lo=F((a*SCALE)//1,SCALE)
        self.hi=-F((-b*SCALE)//1,SCALE)
    def __add__(s,t):
        t=interval(t)
        return I(s.lo+t.lo,s.hi+t.hi)
    __radd__=__add__
    def __neg__(s):return I(-s.hi,-s.lo)
    def __sub__(s,t):return s+(-interval(t))
    def __rsub__(s,t):return -s+t
    def __mul__(s,t):
        t=interval(t)
        v=[x*y for x in (s.lo,s.hi) for y in (t.lo,t.hi)]
        return I(min(v),max(v))
    __rmul__=__mul__
    def __truediv__(s,t):
        t=interval(t)
        need(t.lo>0 or t.hi<0)
        return s*I(1/t.hi,1/t.lo)
    def __rtruediv__(s,t):return interval(t)/s
    def show(s):
        # Decimal intervals rounded outwards, via a fixed base-ten denominator.
        n=10**28
        def fmt(v):
            return ('-' if v<0 else '')+str(abs(v)//n)+'.'+str(abs(v)%n).zfill(28)
        return [fmt((s.lo*n)//1),fmt(-((-s.hi*n)//1))]
def interval(t):
    return t if isinstance(t,I) else I(t)
def expminus(x):
    t=interval(x)
    need(0<=t.lo<=t.hi<=3)
    def series(y,n):
        return sum((-y)**j/factorial(j) for j in range(n+1))
    result=I(series(t.hi,43),series(t.lo,44))
    need(result.lo>0)
    return result

def hit(x):
    y=I(F(33,40))-x
    need(y.lo>=0)
    return (F(5,8)+y/2)*expminus(2*y)
def start(x):
    y=I(F(33,40))-x
    h=hit(x)
    r=expminus(y)
    d=1-r
    call=d*d*(F(469,2474)*(2+r)+F(2944,11133)*(3+2*r+r*r))+F(640,3711)*(y*r*r*r*r-d)
    put=(1+3*y)*expminus(3*y)
    need(0<=call.lo<=call.hi<=1 and 0<=put.lo<=put.hi<=1)
    lam=F(1,2)+h
    eq=F(1,2)/lam
    steady=(3*call+9*put+4*eq*h)/16
    dt=F(7,20)
    ga=F(3,4)
    eb=expminus(dt*ga)
    ea=expminus(dt*lam)
    a=eq+(F(1,2)-eq)*ea
    g=F(3,16)*h*(ea-eb)/(ga-lam)
    b=steady+(F(1,2)-steady)*eb+g*(F(1,2)-eq)
    return b,a

def zero():
    bp,ap=start(F(4,5))
    bn,an=start(0)
    db,da=bp-bn,ap-an
    h=hit(0)
    k=F(3,16)*h
    gap=F(1,4)-h
    need(min(db.lo,-da.hi,k.lo,gap.lo)>0)
    def scaled(t):return db+k*da*(1/expminus(gap*t)-1)/gap
    l=F(2080055800597,10**11)
    r=l+F(1,10**11)
    left,right=scaled(l),scaled(r)
    need(left.lo>0 and right.hi<0)
    # 59 equal zero-drive intervals, the last is the query. All durations are legal.
    parts=59
    need(F(1,20)<l/parts<r/parts<1)
    b,a=bank.advance(np.array([.8,0.]),np.full(2,.5),np.full(2,.5),.35)
    h64=(.625+.5*.825)*np.exp(-1.65)
    d64=.25-h64
    root=log1p(-(b[0]-b[1])*d64/(.1875*h64*(a[0]-a[1])))/d64
    need(float(l)<root<float(r))
    at,ar=bank.advance(np.zeros(2),b,a,root)
    whole=float(at[0]-at[1]),float(ar[0]-ar[1])
    for _ in range(parts):
        b,a=bank.advance(np.zeros(2),b,a,root/parts)
    need(abs(whole[0])<1e-13 and abs(b[0]-b[1])<1e-13 and abs(a[0]-a[1])>1e-9)
    return dict(initial_B_diff=db.show(),initial_A_diff=da.show(),k=k.show(),rate_gap=gap.show(),
                root_bounds=[str(l),str(r)],scaled_left=left.show(),scaled_right=right.show(),
                diagnostic=dict(root_f64=root,pieces=parts,dt=root/parts,whole_BA=whole,
                                split_BA=[float(b[0]-b[1]),float(a[0]-a[1])]))
if __name__=='__main__':
    print(json.dumps(zero(),indent=1,sort_keys=True))
