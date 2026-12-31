"""Fixed-denominator rational enclosures. No transcendental library calls."""
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
S=1<<160
counts=dict(started=0,completed=0,failed=0,tail=0)
def must(ok,why):
    if not ok:raise ValueError(why)
def up(a,b):return -((-a)//b)
def unsigned(d):
    a,b=d.as_integer_ratio()
    return a*S//b,up(a*S,b)
def add(x,y):return x[0]+y[0],x[1]+y[1]
def sub(x,y):return x[0]-y[1],x[1]-y[0]
def mul(x,y):
    p=[a*b for a in x for b in y]
    return min(p)//S,up(max(p),S)
def prob(z):
    a,b=z
    must(a<=b and a<=S and b>=0,'disjoint probability')
    return max(a,0),min(b,S)
def root(x):
    n,d=x.as_integer_ratio()
    a=isqrt(n*S*S//d)
    return a,a+1
def atan_inv(z):
    t=sum((F((-1)**j,(2*j+1)*z**(2*j+1)) for j in range(48)),F())
    return t,t+F(1,97*z**97)
a,b=atan_inv(5);c,d=atan_inv(239)
PI=(16*a-4*d,16*b-4*c)
must(F(314159,100000)<PI[0]<PI[1]<F(314160,100000),'pi')
@lru_cache(maxsize=None)
def exponential(x):
    if not x:return S,S
    if x<0:
        a,b=exponential(-x)
        return S*S//b,up(S*S,a)
    must(x<=8,'exponential range')
    a,b=x.as_integer_ratio()
    vlo=vhi=lo=hi=S
    for k in range(1,129):
        vlo=vlo*a//(b*k)
        vhi=up(vhi*a,b*k)
        lo+=vlo;hi+=vhi
    return lo,hi+vhi

@lru_cache(maxsize=None)
def half(q):
    if q==0:return S//2,S//2
    must(q>0,'Gaussian radial')
    if q>=48:
        counts['tail']+=1
        # Phi(-sqrt(2q)) <= exp(-q) <= (3/8)^48.
        return S-up(S*3**48,8**48),S
    a,b=q.as_integer_ratio()
    lo=hi=0
    vlo=vhi=S
    for j in range(512):
        left=vlo//(2*j+1);right=up(vhi,2*j+1)
        if j&1:lo-=right;hi-=left
        else:lo+=left;hi+=right
        vlo=vlo*a//(b*(j+1))
        vhi=up(vhi*a,b*(j+1))
        if j>=48 and vhi<=2:
            # Remaining alternating integral has modulus at most its first term.
            lo-=vhi;hi+=vhi
            break
    else:raise ArithmeticError('series cap')
    norm=(root(q/PI[1])[0],root(q/PI[0])[1])
    return prob(add((S//2,S//2),mul(norm,(lo,hi))))

def phi(x,v):
    counts['started']+=1
    try:
        must(counts['started']<=400000 and v>0,'CDF budget')
        value=half(x*x/(2*v))
        if x<0:value=S-value[1],S-value[0]
    except Exception:
        counts['failed']+=1
        raise
    counts['completed']+=1
    return value
