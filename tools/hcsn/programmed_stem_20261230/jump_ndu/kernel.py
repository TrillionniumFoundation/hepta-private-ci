"""Outward real-equation checks for a two-state qualification model. No external runtime."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from math import factorial, isqrt, log1p, sinh, tanh

S = 1 << 108               # grid for analytic enclosures
D = 1 << 50                # candidate states, rounded and independently checked
ONE = F(1)
ZERO = F(0)
Term = (F(-1), F(0))
PROFILES = ("exact", "gamma_only", "no_risk")
# (off-diagonal intensity, running utility rate)
ACTIONS = (((F(1,2), F(-1,2)),), ((F(1,8), F(-1,4)), (F(5,8), ZERO)))


def check(ok, msg="qualification failed"):
    if not ok:
        raise ValueError(msg)


def ceildiv(a,b):
    return -(-a//b)


def up(x):
    return F(ceildiv(x.numerator*S, x.denominator), S)


def frac(x):
    check(type(x) in (F,int), "only exact rationals admitted")
    return F(x)


@dataclass(frozen=True)
class I:
    lo:F
    hi:F

    def __post_init__(self):
        check(self.lo <= self.hi)

    @property
    def center(self):
        return (self.lo + self.hi)/2

    @property
    def mag(self):
        return max(abs(self.lo),abs(self.hi))

    def shift(self,x):
        return I(self.lo+x, self.hi+x)

    def scale(self,m):
        return I(m*self.lo,m*self.hi) if m >= 0 else I(m*self.hi,m*self.lo)

    def add(self,o):
        return I(self.lo+o.lo,self.hi+o.hi)

    def sub(self,o):
        return I(self.lo-o.hi,self.hi-o.lo)


def largest(values):
    return I(max(a.lo for a in values), max(a.hi for a in values))


def sqrt_box(x):
    x = frac(x)
    check(x >= 0)
    m = isqrt((x.numerator*S*S)//x.denominator)
    return I(F(m,S), F(m + int(m*m*x.denominator != x.numerator*S*S),S))


@lru_cache(65536)
def logcosh_box(x):
    # |x| <= 1. cosh(x)-1 via first 17 nonconstant terms.
    # log(1+t) = 2 atanh(t/(2+t)), nonnegative terms and geometric tails.
    x = abs(frac(x))
    check(x <= 1)
    if x == 0:
        return I(ZERO,ZERO)
    z = x*x
    a = z.numerator*S//z.denominator
    b = ceildiv(z.numerator*S,z.denominator)
    low = high = S
    l = h = 0
    for k in range(1,18):
        den = S*2*k*(2*k-1)
        low = low*a//den
        high = ceildiv(high*b,den)
        l += low
        h += high
    h += ceildiv(2*S,factorial(36))
    ll = l*S//(2*S+l)
    hh = ceildiv(h*S,2*S+h)
    check(4*hh <= S)
    zlo = ll*ll//S
    zhi = ceildiv(hh*hh,S)
    tl = th = 0
    for k in range(30):
        tl += ll//(2*k+1)
        th += ceildiv(hh,2*k+1)
        ll = ll*zlo//S
        hh = ceildiv(hh*zhi,S)
    th += ceildiv(16*S,15*61*4**61)
    return I(F(2*tl,S), F(2*th,S))


@dataclass(frozen=True)
class Profile:
    M:F = ONE
    R:F = F(1,2)
    beta:F = ONE
    rho:F = ONE
    lam:F = F(1,4)
    actions:tuple = ACTIONS

    @property
    def kappa(self):
        return self.rho-self.lam

    @property
    def qbar(self):
        return max(q for row in self.actions for q,_ in row)

    @property
    def limit(self):
        return ONE if self.qbar <= 1 else ONE/self.qbar

    def validate(self,g,step):
        for z in (self.M,self.R,self.beta,self.rho,self.lam,*g,step):
            frac(z)
        check(0 <= self.M <= 1 and self.rho > self.lam >= 0 and self.beta >= 0)
        check(self.beta*self.M <= 1)
        check(0 <= self.R <= self.rho*self.M-self.lam*logcosh_box(self.M).hi)
        check(len(g)==len(self.actions)==2 and all(-self.M <= z <= 0 for z in g))
        for row in self.actions:
            check(len(row)>0)
            for q,r in row:
                check(frac(q)>=0 and -self.R<=frac(r)<=0)
        check(0 < step <= self.limit)

    def constants(self):
        M,R,b,r,l,q = self.M,self.R,self.beta,self.rho,self.lam,self.qbar
        B = q*M+R+b*(sqrt_box(1+q*M*M).hi-1)+r*M+l*logcosh_box(M).hi
        E = b*q*q*M*M/2
        L = 2*q*(1+b*M)+r+l
        CT = E+(r+l)*(B+E*self.limit)
        return dict(B=B,E=E,L=L,CT=CT,C=CT+L*B/2)


P = Profile()
C = P.constants()


def moments(value,other,q,step):
    d = other-value
    p = step*q
    check(0<=p<=1 and step>0)
    b = q*d
    gamma = q*d*d
    mean = (1-p)*value+p*other
    var = (1-p)*(value-mean)**2 + p*(other-mean)**2
    check(mean == value+step*b and var/step == gamma-step*b*b >= 0)
    return mean,var,b,gamma


def reward(rate,other_diff,step,mode="exact"):
    # Drift + running reward - risk, before f. step=0 gives the ODE generator.
    q,r = rate
    b = q*other_diff
    gamma = q*other_diff**2
    check(mode in PROFILES and 0 <= q*step <= 1)
    risk = gamma-step*b**2 if mode=="exact" else gamma if mode=="gamma_only" else ZERO
    return sqrt_box(1+risk).scale(-P.beta).shift(P.beta + b+r)


def f(value):
    return logcosh_box(value).scale(P.lam).shift(P.rho*value)


def h(value,step):
    return f(value).scale(step).shift(value)


def seed(x):
    # Proposal only. The true residual is enclosed below, including grid storage.
    return F(max(-D,min(0,round(x*D))),D)


def inverse_proposal(rhs,step):
    u,d = float(rhs.center),float(step)
    x = u/(1+d)
    for _ in range(5):
        lc = log1p(2*sinh(x/2)**2)
        x -= (x + d*(x+lc/4)-u)/(1+d*(1+tanh(x)/4))
    return seed(x)


def step_once(v,step,mode="exact",policy=None):
    # All action intervals, then the maximum BEFORE the common inverse.
    ys, actions, gaps = [],[],[]
    residual = ZERO
    for i,row in enumerate(ACTIONS):
        rr = [reward(a,v[1-i]-v[i],step,mode) for a in row]
        if policy is None:
            a = max(range(len(row)),key=lambda k:rr[k].center)
            mx = largest(rr)
            gaps.extend(rr[a].lo-x.hi for k,x in enumerate(rr) if k!=a)
        else:
            a = policy[i]
            mx = rr[a]
        rhs = mx.scale(step).shift(v[i])
        y = inverse_proposal(rhs,step)
        residual = max(residual,h(y,step).sub(rhs).mag)
        ys.append(y)
        actions.append(a)
    return tuple(ys),tuple(actions),residual,min(gaps,default=None)


def run_grid(n,mode="exact",policy=None):
    check(n>=2)
    step = F(2,n)
    P.validate(Term,step)
    alpha = 1/(1+P.kappa*step)
    # The gamma-only approximation need not be order-preserving.
    factor = alpha*(1+2*P.beta*P.qbar*P.M*step) if mode=="gamma_only" else alpha
    v = Term
    err = res = ZERO
    policies = []
    mingap = None
    for k in range(n):
        point,acts,r,gap = step_once(v,step,mode,None if policy is None else policy[k])
        if gap is not None:
            margin = gap-4*P.qbar*(1+P.beta*P.M)*err
            check(margin>0,"decision gap not certified")
            mingap = margin if mingap is None else min(margin,mingap)
        res = max(r,res)
        err = up(factor*err+alpha*r)
        # Includes a posteriori membership even for the nonstandard gamma mode.
        check(all(-P.M+err<=t<=-err for t in point),"enclosure left box")
        v = point
        policies.append(acts)
    return v,err,policies,res,mingap


def induced_bounds(v,e,w,a):
    return tuple(I(x-y-e-a,x-y+e+a) for x,y in zip(v,w,strict=True))


def sup_bounds(intervals):
    low = max(max(x.lo,-x.hi,ZERO) for x in intervals)
    return I(low,max(x.mag for x in intervals))
