"""Generate conservative, nonnegative event-time weights using integer enclosures."""
from math import isqrt
from fractions import Fraction as F
from functools import lru_cache
import numpy as np
BITS=31
Q=1<<BITS
Z=1<<180
HALF=Z//2
NMAX=512
T=F(9,2)
M=F(1,8)
S=F(4,5)
POLICY=[(F(17,20),F(1,5)),(F(27,40),F(3,20)),(F(21,20),F(1,4))]
INITIAL=[(F(1,2),F(0)),(F(7,8),F(0)),(F(17,20),F(3,40)),(F(17,20),F(1,5))]
def need(ok,why):
    if not ok:raise ValueError(why)
def ceil(x,y):return -((-x)//y)
def pi():
    # Machin formula, even-length alternating partial sums end with a negative term.
    def atan(k):
        s=sum(F((-1)**j,(2*j+1)*k**(2*j+1)) for j in range(52))
        return s,s+F(1,105*k**105)
    a,b=atan(5);c,d=atan(239)
    return (16*a-4*d)*Z//1,ceil((16*b-4*c)*Z,1)
PL,PU=pi()
def product(x,y):
    a,b=x;c,d=y
    need(0<=a<=b and 0<=c<=d,'positive product')
    return a*c//Z,ceil(b*d,Z)
def expneg(t):
    need(0<=t<=50,'exp')
    D=1<<86
    n,d=t.numerator,t.denominator*D
    a=Z-ceil(Z*n,d);b=ceil(Z*d,n+d)
    for _ in range(86):
        a=a*a//Z;b=ceil(b*b,Z)
    need(0<=a<=b<=Z,'exp range')
    return a,b
def tail(z2):
    """Phi(-sqrt(z2)) in units 1/Z."""
    need(z2>=0,'square')
    if z2==0:return HALF,HALF
    if z2>=100:
        # Mills. Use 1/sqrt(2*pi)<1.
        return 0,ceil(expneg(F(50))[1],10)
    n,d=z2.numerator,z2.denominator
    root=(isqrt(n*Z**3//(2*d*PU)),1+isqrt(n*Z**3//(2*d*PL)))
    low=Z;high=ceil(4*Z,3)
    for j in range(200,0,-1):
        den=d*(2*j+1)
        low=Z+n*low//den
        high=Z+ceil(n*high,den)
    l,u=product(product(root,expneg(z2/2)),(low,high))
    return max(0,HALF-u),min(HALF,HALF-l)
def cdfminus(num,den):
    lo,hi=tail(num*num/den)
    return (lo,hi)if num>=0 else(Z-hi,Z-lo)
def times(x,c):
    a,b=x
    need(c>=0 and a<=b,'times')
    return a*c.numerator//c.denominator,ceil(b*c.numerator,c.denominator)
def add(x,y):return x[0]+y[0],x[1]+y[1]
def sub(x,y):return x[0]-y[1],x[1]-y[0]
@lru_cache(None)
def cdfmoment(d,r,time):
    # Absolute time first moment and CDF of r + tau_d, unconditional on finite arrival.
    v=time-r
    if v<=0:return (0,0),(0,0)
    y=S*S*v
    A=cdfminus(d+M*v,y)
    B=product(expneg(2*M*d/(S*S)),cdfminus(d-M*v,y))
    mass=add(A,B)
    moment=add(times(sub(B,A),d/M),times(mass,r))
    need(0<=mass[0]<=mass[1] and moment[1]>=0,'interval')
    return mass,(max(0,moment[0]),moment[1])
def quantize(z):
    a,b=z
    need(0<=b and a<=b and b-a<Z//(Q*100),'enclosure width')
    code=max(0,a*Q//Z)
    need(0<=code<=Q and (b*Q-code*Z)*100<101*Z,'per slot')
    return code
def weights(d,r,n):
    count=int(T*n)
    m,g=cdfmoment(d,r,F(0))
    vals=[]
    for j in range(count):
        w,h=cdfmoment(d,r,F(j+1,n))
        total=sub(w,m)
        right=sub(times(sub(h,g),F(n)),times(total,F(j)))
        left=sub(total,right)
        vals.append([quantize(left),quantize(right),quantize(total)])
        m,g=w,h
    out=np.asarray(vals,dtype='<u4')
    need(np.all(out[:,:2].sum(1)<=out[:,2])and int(out[:,2].sum())<=Q,'sub-probability')
    # Directed lower rounding separately need not imply sum of projected codes <= floor(total.lo)
    # when endpoints straddle a quantizer boundary. The explicit check above covers our bank.
    return out
def generate(d):
    for n in (32,64,128,256,512):
        values=np.stack([weights(a,h,n)for a,h in INITIAL+POLICY])
        with (d/('flow'+str(n)+'.npy')).open('xb')as f:np.save(f,values,allow_pickle=False)
        print(n,values.shape,cdfmoment.cache_info(),flush=True)
