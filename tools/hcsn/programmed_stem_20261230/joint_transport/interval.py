"""Outward rational interval certificate for the idealized HCSN clock equations.

The interval covers every second event time in [0,2]. Matrix inputs to this
claim are *effective* binary64 coefficients checked in recode.py, not raw BLAS.
"""
from fractions import Fraction as F
from coordinates import require
S=10**15

def down(x):return F((F(x)*S).__floor__(),S)
def up(x):return -down(-F(x))

def eneg(x):
    # exp(-x). For x>=0 the terms after index 62 alternate and decrease.
    if x<0:
        p,q=eneg(-x)
        return 1/q,1/p
    require(x<=7)
    term=total=F(1)
    for j in range(1,62):
        term=term*(-x)/j
        total+=term
    return total,total+term*(-x)/62

def box(x):return x if isinstance(x,I) else I(x)

class I:
    def __init__(self,a,b=None):
        self.l=down(a)
        self.h=up(a if b is None else b)
        require(self.l<=self.h)
    def __neg__(self):return I(-self.h,-self.l)
    def __add__(self,y):
        y=box(y)
        return I(self.l+y.l,self.h+y.h)
    __radd__=__add__
    def __sub__(self,y):return self+(-box(y))
    def __rsub__(self,y):return box(y)+(-self)
    def __mul__(self,y):
        y=box(y)
        v=[a*b for a in (self.l,self.h) for b in (y.l,y.h)]
        return I(min(v),max(v))
    __rmul__=__mul__
    def __truediv__(self,y):
        y=box(y)
        require(y.l*y.h>0,"interval pole")
        return self*I(1/y.h,1/y.l)
    def __rtruediv__(self,y):return box(y)/self
    def expneg(self):return I(eneg(self.h)[0],eneg(self.l)[1])
    def digits(self):return [int(self.l*S),int(self.h*S)]

def constants(x):
    y=F(33,40)-x
    require(0<=y<=2)
    r=I(y).expneg()
    d=1-r
    call=d*d*((2+r)*469/2474+(3+2*r+r*r)*2944/11133)+(y*r*r*r*r-d)*640/3711
    call=I(max(0,min(1,call.l)),max(0,min(1,call.h)))
    put=I(3*y).expneg()*(1+3*y)
    hit=(F(5,8)+y/2)*r*r
    rate=F(1,2)+hit
    eq=I(F(1,2))/rate
    steady=(3*call+9*put+4*eq*hit)/16
    return rate,hit,eq,steady

def step(x,b,a,t):
    lam,h,eq,y=constants(x)
    r=I(F(3,4))
    p=(r*t).expneg()
    q=(lam*t).expneg()
    g=(h*3/16)*(q-p)/(r-lam)
    return p*b+(1-p)*y+g*(a-eq), q*a+(1-q)*eq

def certificate():
    states=[]
    for x in (F(0),F(4,5),F(-4,5)):
        duration=I(F(1,20))+I(F(19,20))/(1+I(x/4).expneg()*13/6)
        b,a=step(x,I(F(1,2)),I(F(1,2)),duration)
        require(0<=b.l and b.h<=1 and 0<=a.l and a.h<=1)
        states.append((b,a))
    lam,h,eq,y=constants(F(0))
    require(0<lam.l<lam.h<F(3,4) and 0<h.l<h.h<F(1,4))
    require(0<=y.l and y.h<=1 and 0<=eq.l and eq.h<=1)
    # Every second event has a common positive factor exp(-3t/4); after
    # removing it the response differences are affine in increasing k(t).
    data=[]
    for time in [0,2]:
        t=I(time)
        vals=[6*(step(F(0),b,a,t)[0]-F(3,8)) for b,a in states]
        c=vals[0];d=vals[1]-c;e=vals[2]-c
        need_d=d+e
        require(d.l>F(112,1000) and e.h<0 and need_d.l>F(94,1000))
        # A positive left multiplier that yields a constant row.
        dual=1+c*(18/d+2/need_d)
        require((dual.l>0 if time==0 else dual.h<0))
        data.append(dict(time=time,c=c.digits(),d=d.digits(),e=e.digits(),
                         d_plus_e=need_d.digits(),dual=dual.digits()))
    # Exact lower bound on d+e over the whole interval. Both b and a increments
    # have the checked signs, so both positive responses decrease.
    for l,r in [(1,None),(1,2)]:
        v=states[l][1]-states[0][1]
        if r is not None:v+=states[r][1]-states[0][1]
        require(v.h<0)
    # h<1/4, t<=2: g<=3/32 and b(t) in [-3/32,1+3/32]; |6(b-3/8)|<5.
    eps=F(1,65536)
    coefficient_error=20*5*eps
    margin=F(94,10000)
    bias=F(1,256)
    leftover=min(margin-bias,bias)-coefficient_error
    require(leftover>F(23,10000))
    return dict(scale=S,endpoint_intervals=data,mixed_margin_strict="47/5000",
                threshold=str(bias),effective_coefficient_error_limit=str(eps),
                certified_margin_at_least=str(leftover),lag_interval=[0,2],
                includes_ideal_real_dynamics=True,includes_raw_matrix_blas=False,
                requires_uniform_threshold=True,admission_claimed=False)
