"""Enclosures for the exact fixed-generator model. Integer interval endpoints.
Python float values serve only as search hints and for presentation.
"""
from fractions import Fraction as F
from math import isqrt, exp as fexp
from functools import lru_cache

DIGITS = 66
S = 10**DIGITS

def ceil(a,b):
    return -((-a)//b)

class I:
    __slots__ = ("l", "h")
    def __init__(self,x=0):
        if isinstance(x,I):
            self.l,self.h=x.l,x.h
        elif isinstance(x,int):
            self.l=self.h=x*S
        else:
            x=F(x)
            self.l=x.numerator*S//x.denominator
            self.h=ceil(x.numerator*S,x.denominator)
    @classmethod
    def raw(cls,l,h):
        if l>h: raise ArithmeticError("reversed interval")
        p=object.__new__(cls)
        p.l,p.h=l,h
        return p
    def __neg__(self): return I.raw(-self.h,-self.l)
    def __add__(self,x):
        x=I(x)
        return I.raw(self.l+x.l,self.h+x.h)
    __radd__=__add__
    def __sub__(self,x): return self+(-I(x))
    def __rsub__(self,x): return I(x)+(-self)
    def __mul__(self,x):
        if isinstance(x,int):
            if x>=0: return I.raw(self.l*x,self.h*x)
            return I.raw(self.h*x,self.l*x)
        x=I(x)
        z=(self.l*x.l,self.l*x.h,self.h*x.l,self.h*x.h)
        return I.raw(min(z)//S,ceil(max(z),S))
    __rmul__=__mul__
    def __truediv__(self,x):
        if isinstance(x,int) and x>0:
            return I.raw(self.l//x,ceil(self.h,x))
        x=I(x)
        if x.l<=0<=x.h: raise ArithmeticError("division touches zero")
        return self*I.raw((S*S)//x.h,ceil(S*S,x.l))
    def __rtruediv__(self,x): return I(x)/self
    def sqrt(self):
        if self.l<0: raise ArithmeticError("negative root")
        return I.raw(isqrt(S*self.l),isqrt(S*self.h)+1)
    def flo(self): return F(self.l,S)
    def fhi(self): return F(self.h,S)
    def mid(self): return (self.l+self.h)/(2*S)
    def save(self): return [str(self.l),str(self.h)]
    def contains(self,x):
        return self.flo()<=F(x)<=self.fhi()

def exp(x):
    """On |x|<=8, reduce by 16, sum 0..56 and enclose the remaining series."""
    x=I(x)
    if max(abs(x.l),abs(x.h))>8*S: raise ArithmeticError("exp domain")
    y=x/16
    acc=I(1)
    for k in range(56,0,-1): acc=1+y*acc/k
    # The tail is bounded by 2 * (1/2)^57 / 57! < 1e-66.
    acc=acc+I.raw(-1,1)
    for k in range(4): acc=acc*acc
    return acc

def _log12(x):
    """Use 2 atanh((x-1)/(x+1)) on [1,2]."""
    if not S<=x.l<=x.h<=2*S: raise ArithmeticError("log reduction")
    t=(x-1)/(x+1)
    acc=I(0)
    for k in range(161,0,-2): acc=I(1)/k+t*t*acc
    # 2*(1/3)^163/(1-1/9) < 1e-66.
    return 2*t*acc+I.raw(-1,1)

LOG2=_log12(I(2))
def _logpoint(n):
    if n<=0: raise ArithmeticError("log of nonpositive point")
    p=0
    d=S
    while n<d: n*=2; p-=1
    while n>2*d: d*=2; p+=1
    return _log12(I(F(n,d)))+p*LOG2

def log(x):
    x=I(x)
    return I.raw(_logpoint(x.l).l,_logpoint(x.h).h)

def atan_reciprocal(k):
    # Alternating series with explicit first omitted term.
    v=sum((F((-1)**n,(2*n+1)*k**(2*n+1)) for n in range(60)),F())
    err=F(1,121*k**121)
    return I.raw(I(v-err).l,I(v+err).h)

PI=16*atan_reciprocal(5)-4*atan_reciprocal(239)
INV_SQRT_2PI=1/(2*PI).sqrt()

def normal(x):
    x=I(x)
    if max(abs(x.l),abs(x.h))>4*S: raise ArithmeticError("CDF domain")
    y=-x*x/2
    # Integral exp(-s^2/2) from 0 to x. Horner terms 0..139.
    acc=I(0)
    for n in range(139,-1,-1): acc=I(1)/(2*n+1)+y*acc/(n+1)
    # Absolute integral tail <= 4 * 8^140/140! / (1-8/141) < 1e-66.
    return I(1)/2+(x*acc+I.raw(-1,1))*INV_SQRT_2PI

def positive(x):
    if I(x).l<=0: raise ArithmeticError("expected a strict positive enclosure")
    return x

class IntervalHX:
    """Same fixed HX formula, independently evaluated over exact binary inputs."""
    def __init__(self,physical):
        p={k:I(v) for k,v in physical["financial_parameters"].items()}
        cfg=physical["frozen_configuration"]
        self.a,self.tau=I(cfg["reset_gap"]),I(cfg["delay"])
        r=self.r=p["r"]
        self.q=q=r+p["liquidity"]
        self.var=v=p["sigma"]*p["sigma"]
        self.mu=mu=r-p["delta"]-v/2
        self.m=m=p["maturity"]
        self.width=p["sigma"]*m.sqrt()
        d=(mu*mu+2*v*r).sqrt()
        self.eta=eta=(d-mu)/v
        self.g=g=(d+mu)/v
        self.scale=(eta+g)*v/2
        self.delta=p["delta"]
        self.amort=am=p["coupon"]/m/q
        face=p["principal"]/m
        self.term=term=(face-am)*exp(-q*m)
        overhead=(1-p["tax"])*p["coupon"]+face
        self.fixed=fixed=am+term-overhead
        mF=sum(self.j(eta-power,c) for power,c in self.terms(I(0)))
        mG=sum(self.j(eta-power,c) for power,c in self.terms(q))
        self.b=b=(-fixed/eta+term*mF+am*mG)/(self.delta/(eta-1)+p["recovery"]/m*mG)
        self.recovery=R=p["recovery"]*b/m
        for x in [eta-1,g,b,face-R,am-R,m,r,self.delta,p["sigma"]]: positive(x)
        f=(R-overhead)/r
        self.f=f
        self.an=((1-eta)*b-eta*f)/(g+eta)
        self.ap=(-(1+g)*b-g*f)/(g+eta)
        self.s=exp(-r*self.tau)
        self.K0=self.s*self.equity(self.a)
        B=physical["domain"]["returned_bounds"]
        self.low,self.widthK=I(B["cost_low"]),I(B["delta_cost"])
        self.high=self.low+self.widthK
        self.Nmax=I(B["N_max"])
        self.MN=I(B["M_N"])
        self.qmax=I(F(3,4))
        self.es=self.qmax/(self.widthK/4*self.Nmax)
        self.ns=self.qmax/(self.widthK/4*self.MN)
        self.cl,self.ch=map(I,B["wide_threshold_interval"])
        self.xmin,self.xmax=map(I,B["active_x_interval"])
        self.domain_checks=self.domain()
    def terms(self,q):
        d=(self.mu*self.mu+2*self.var*q).sqrt()
        return [((d-self.mu)/self.var,-d*self.m),((-d-self.mu)/self.var,d*self.m)]
    def j(self,k,c):
        # No removable k=0 occurs in the registered shape, checked by division.
        z=c/self.width
        v=k*self.width
        return (normal(z)-exp(-k*c+v*v/2)*normal(z-v))/k
    def power(self,x,p):
        e=exp(p*x)
        return e/(self.eta-p)+(e-exp(-self.g*x))/(p+self.g)
    def passage(self,x,q):
        value=I(0)
        for v,c in self.terms(q):
            value+=exp(v*x)*(self.j(self.eta-v,c-x)-self.j(-self.g-v,c-x))
            value+=exp(-self.g*x)*self.j(-self.g-v,c)
        return value
    def equity(self,x):
        return (self.delta*self.b*self.power(x,1)+self.fixed*self.power(x,0)
                -self.term*self.passage(x,I(0))+(self.recovery-self.amort)*self.passage(x,self.q))/self.scale
    @lru_cache(maxsize=None)
    def equity_binary(self,x): return self.equity(I(x))
    def rho(self,c): return 1-self.s*exp(-self.g*(self.a-c))
    def curve(self,c):
        first=self.b*exp(c)
        second=self.an*exp(-self.g*c)
        third=self.ap*exp(self.eta*c)
        d=first-self.g*second+self.eta*third
        return self.K0-first-second-third-self.f-d*self.rho(c)/self.g,d
    def domain(self):
        a,b=self.cl,self.ch
        positive(b-a);positive(-b);positive(self.a-b);positive(self.tau)
        positive(self.xmin-b)
        Q=(1+self.g)*self.b*exp(a) # ap>0 verified, its positive term can be dropped.
        positive(self.ap);positive(Q)
        rho=positive(self.rho(b))
        N=exp(-self.g*(self.xmin-b))/rho
        M=self.g*self.g*N/(rho*rho*Q)
        checks={"Q_lower":Q,"rho_lower":rho,"N_upper":N,"MN_upper":M,
                "N_slack":self.Nmax-N,"MN_slack":self.MN-M,
                "low_margin":self.low-self.curve(b)[0],
                "high_margin":self.curve(a)[0]-self.high}
        return {k:positive(v).save() for k,v in checks.items()}
    def cost_hint(self,c):
        g=self.g.mid()
        a=self.b.mid()*fexp(c)
        b=self.an.mid()*fexp(-g*c)
        d=self.ap.mid()*fexp(self.eta.mid()*c)
        rho=1-self.s.mid()*fexp(-g*(self.a.mid()-c))
        return self.K0.mid()-a-b-d-self.f.mid()-(a-g*b+self.eta.mid()*d)*rho/g
    def invert(self,K):
        """Prove inversion with strict endpoint signs. Float loop only proposes a bracket."""
        k=K.mid()
        lo,hi=self.cl.mid(),self.ch.mid()
        for _ in range(45):
            mid=(lo+hi)/2
            if self.cost_hint(mid)>k: lo=mid
            else: hi=mid
        cen=I((lo+hi)/2)
        for power in [12,11,10,9]:
            width=10**(DIGITS-power)
            a,b=I.raw(cen.l-width,cen.l-width),I.raw(cen.h+width,cen.h+width)
            if self.cl.h>=a.l or self.ch.l<=b.h: continue
            if self.curve(a)[0].l>K.h and self.curve(b)[0].h<K.l:
                return I.raw(a.l,b.h)
        raise ArithmeticError("no provable inverse bracket")
    def channels(self,c,x):
        if I(x).l<self.xmin.l or I(x).h>self.xmax.h: raise ValueError("invalid active input")
        hit=exp(-self.g*(I(x)-c))
        d=self.curve(c)[1]
        U=self.equity_binary(x)+d*hit/self.g
        N=hit/self.rho(c)
        return U,N
    def z(self,K): return log(K-self.low)-log(self.high-K)
