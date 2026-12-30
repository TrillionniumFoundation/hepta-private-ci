"""CPU-only rational enclosures for a 41-unit, five-clock differential readout.
No arrays, model files, masks or transcendental library calls are needed.
"""
from fractions import Fraction as F
from math import isqrt,factorial
from functools import lru_cache
import json

U=F(1,2**24)
ETA=F(1,2**126)
S=2**174
FP=False
COST=(1,2,4,8,16,-5,-8,4,1,-128)
SPECS=((1024,24),(2048,30),(2560,38))

def require(v,what):
    if not v:raise ValueError(what)

def down(z):return F((z*S)//1,S)
def up(z):return -down(-z)

class I:
    def __init__(self,a,b=None):
        self.l=down(F(a));self.h=up(F(b if b is not None else a))
        require(self.l<=self.h,'interval')
    def amp(self):return max(abs(self.l),abs(self.h))
    def width(self):return self.h-self.l
    def __neg__(self):return I(-self.h,-self.l)
    def __add__(self,y):
        y=iv(y);return rn(self.l+y.l,self.h+y.h)
    __radd__=__add__
    def __sub__(self,y):return self+(-iv(y))
    def __rsub__(self,y):return iv(y)+(-self)
    def __mul__(self,y):
        y=iv(y);p=[x*v for x in (self.l,self.h) for v in (y.l,y.h)]
        return rn(min(p),max(p))
    __rmul__=__mul__
    def __truediv__(self,y):
        y=iv(y);require(y.l>0,'positive denominator')
        return self*I(1/y.h,1/y.l)
    def __rtruediv__(self,y):return iv(y)/self
    def clamp(self,lo,hi):
        return I(max(lo,min(self.l,hi)),max(lo,min(self.h,hi)))
    def display(self):return [float(self.l),float(self.h)]

def iv(x):return x if isinstance(x,I) else I(x)
def rn(lo,hi,units=1):
    # The error interval includes exact execution, fusion of elementary
    # operations, and a tiny absolute allowance for gradual/flush underflow.
    if lo==hi==0:return I(0)
    require(max(abs(lo),abs(hi))<2**40,'unexpected magnitude')
    error=units*U*max(abs(lo),abs(hi))+ETA if FP else 0
    return I(lo-error,hi+error)
def constant(f):return rn(f,f)

def sqrt_iv(x):
    a=iv(x)
    require(a.l>0,'sqrt')
    return rn(F(isqrt((a.l*S*S)//1),S),F(isqrt((a.h*S*S)//1)+1,S))

# Taylor at zero, alternating on [-1,0]. For x<=-30 use a positive sum for exp(30).
require(sum(F(30**j,factorial(j)) for j in range(61))>10**13,'tail')
@lru_cache(None)
def enclosure(x):
    if x<=-30:return F(0),F(1,10**(13*int((-x)//30)))
    require(-1<=x<=0,'exp domain')
    term=total=F(1)
    for n in range(1,25):
        term=term*x/n;total+=term
    return down(total+term*x/25),up(total)

def transc(x,shift=0):
    x=iv(x)
    if x.l==x.h==0:return I(1-shift)
    lo=enclosure(x.l)[0]-shift;hi=enclosure(x.h)[1]-shift
    return rn(lo,hi,4)
def exp(x):return transc(x)
def expm1(x):return transc(x,1)

def coefficients():
    d1=F(5,9);d2=(1+4*d1)/9;s=F(2,3)
    r=(3*d2-s*d1)/(3-s);j=2*(d2-r);k=1+2*(1-d2)
    w=3*j/5;u=(j+6*w)/5;b=(k/2+u-w)/3;a=k/4-b-u
    require(2*a+3*u-w==b,'off call')
    return tuple(constant(x/b) for x in (a,u,w))

def block(pre):
    A,V,W=coefficients()
    dt=constant(F(21,40))
    x=constant(F(33,40))-pre
    require(x.l>30 or x.h<-30,'saturation')
    y=x.clamp(0,200)
    z=exp(-y);zz=z*z
    gap=-expm1(-y)
    call=(gap*gap*(A*(2+z)+V*(3+2*z+zz))+W*(y*zz*zz-gap)).clamp(0,1)
    put=((1+3*y)*exp(-3*y)).clamp(0,1)
    if x.l>0:hit=( (F(5,8)+y/2)*zz ).clamp(0,1)
    else:hit=(1-F(3,8)*exp(2*x)).clamp(0,1)
    lam=I(F(1,2))+hit
    eq=I(F(1,2))/lam
    steady=(3*call+9*put+4*eq*hit)/16
    db=exp(-I(F(3,4))*dt);da=exp(-lam*dt)
    gap=(lam-F(3,4))*dt
    require(gap.l>F(1,10000) or gap.h<-F(1,10000),'near branch')
    a=gap if gap.l>0 else -gap
    tail=(db if gap.l>0 else da)*(-expm1(-a)/a)
    integ=dt*tail
    g=I(F(3,16))*hit*integ
    rb=-expm1(-I(F(3,4))*dt)*steady-g*eq
    ra=-expm1(-lam*dt)*eq
    return db,g,rb,da,ra

def wave(off,on):
    z=[]
    for j in range(5): # 4 denotes the all-off reference
        b=r=I(F(1,2))
        for t in range(5):
            db,g,rb,da,ra=on if t==j and j<4 else off
            b,r=db*b+g*r+rb,da*r+ra
        z.append(6*(b-F(3,8)))
    return z

def projection(width):
    # Projection assumed diagonal (±sqrt(width)/8 in 15 channels).
    # Weight constructor and projection also allow binary32 rounding.
    scale=sqrt_iv(width)/8
    x=scale*1
    eps=constant(F(1,1000000))
    sq=x*x
    # At most 14 effective additions, all nonnegative.
    a=15*sq.l;b=15*sq.h
    total=I(a*(1-U)**14-16*ETA,b*(1+U)**14+16*ETA)
    normalized=x/sqrt_iv(total/width+eps)
    inv=sqrt_iv(I(F(15,64))+eps)*8/sqrt_iv(width)
    weight=32*inv
    gain=weight*normalized
    pre=[gain+gain-32,gain-gain-32,-gain-gain-32]
    gate=normalized*(256*inv)-128
    require(31<pre[0].l and pre[0].h<33,'on range')
    require(all(-100<q.l and q.h<-31 for q in pre[1:]),'off range')
    require(gate.l>120,'gate')
    require(exp(-gate).h<U/2,'logistic saturation')
    return dict(pre=[q.display() for q in pre],gate=gate.display())

def gamma(n):
    require(n*U<1,'round budget')
    return n*U/(1-n*U)

def mode(fp):
    global FP
    FP=fp
    off=block(I(-100,-31))
    on=block(I(31,33))
    ranges=wave(off,on)
    lo=[v.l-ranges[-1].h for v in ranges[:-1]]
    require(min(lo)>F(19,100),'nonzero pulse')
    B=sum(map(abs,COST))*sum(1/v for v in lo)
    M=max(v.amp() for v in ranges)
    diameter=max(v.width() for v in ranges)
    # Ratios to the ideal response-calibrated weights. Covers a 40-term
    # reference reduction, layer factors and the rounded denominator.
    kappa=((1+U)**48/(1-U)-1) if fp else 0
    waveform=2*B*diameter
    coefficient=2*B*kappa*M
    rounding=2*B*(1+kappa)*M*gamma(42)+F(1,10**28) if fp else 0
    total=waveform+coefficient+rounding
    require(total<F(1,2),'insufficient rounding margin')
    return dict(range=[q.display() for q in ranges],delta_lower=list(map(float,lo)),
                scaled_l1_upper=float(2*B),max_response=float(M),
                waveform_diameter=float(diameter),waveform_bound=float(waveform),
                coefficient_bound=float(coefficient),dot_bound=float(rounding),
                total_bound=float(total),rounding_margin=float(F(1,2)-total),
                uniform_extra_response_tolerance=float((F(1,2)-total)/(2*B*(1+kappa)*(1+gamma(42)))))

def main():
    real=mode(False)
    fp=mode(True)
    return dict(count=2**40,cost=COST,score_limits=[4*sum(min(v,0) for v in COST),4*sum(max(v,0) for v in COST)],
                real=real,binary32=fp,projection={str(w):projection(w) for w,l in SPECS})
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
