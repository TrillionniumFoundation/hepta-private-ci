"""Rational enclosures for the value of early resolution with no further action."""
from fractions import Fraction as F
from math import isqrt
import json

S=10**20
EPS=F(1,20)
LAM=F(1,5)


def penalty(var):
    x=var+EPS**2
    k=isqrt(S*S*x.numerator//x.denominator)
    assert F(k*k,S*S)<=x<F((k+1)**2,S*S)
    return LAM*(F(k,S)-EPS),LAM*(F(k+1,S)-EPS)


def ce(values):
    p=sum(values,F())/len(values)
    d=sum(max(F(),p-y)**2 for y in values)/len(values)
    a,b=penalty(d)
    return p-b,p-a


def example(n):
    terminal=[F(1)]*n+[F(0)]*(4-n)
    x,y=ce(terminal)
    a,b=ce(terminal[:2])
    c,d=ce(terminal[2:])
    # The derivative bound of the downside driver ensures coordinate monotonicity.
    u,v=ce([a,c])[0],ce([b,d])[1]
    lo,hi=u-y,v-x
    assert hi-lo<F(1,10**17)
    if n==3:
        assert F(4018463,10**9)<lo<hi<F(4018464,10**9) and lo>F(1,256)
    else:
        assert F(-18851246,10**9)<lo<hi<F(-18851245,10**9)
    return dict(success=n,range_exact=[str(lo),str(hi)],direct=float(x),early=float(u),
         gain=float(lo),net=float(lo-F(1,256)))


if __name__=='__main__':
    print(json.dumps([example(i) for i in (1,3)],indent=2))
