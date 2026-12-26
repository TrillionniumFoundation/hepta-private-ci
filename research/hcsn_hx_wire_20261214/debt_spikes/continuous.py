"""Integer interval checks for both strictly pasted He-Xiong contracts.

Run from this directory with Python 3. The decision path imports no numerical
library and uses only integer arithmetic with outward interval endpoints.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from functools import lru_cache
from math import factorial
import json

from hx_crossing import I, S, PHI0, check, zero, r, delta, R, sigma, tax, a, d, beta, eps
from hx_crossing import cdf as cdf_short, exp as exp_short, kappa, z

HERE = Path(__file__).resolve().parent
one = I(1)
step = I(38,100)


def exp(u):
    if max(abs(u.lo),abs(u.hi)) <= 3*S:
        return exp_short(u)
    half = exp(u/2)
    return half*half


# Integral of exp(-t^2/2) on [0, |x|], series through index 80.
check(4*8**81*S < 163*factorial(81), "CDF remainder")


@lru_cache(None)
def cdf_point(n):
    x = I.raw(n,n)
    if abs(n)<=3*S:
        return cdf_short(x)
    check(abs(n)<=4*S, "CDF domain")
    t = -x*x/2
    v = I(1,161)
    for j in range(79,-1,-1):
        v = t*v/(j+1)+I(1,2*j+1)
    return I(1,2)+PHI0*x*v+I.raw(-1,1)


def cdf(u):
    return I.raw(cdf_point(u.lo).lo,cdf_point(u.hi).hi)


def bounds(v):
    return [v.lo,v.hi]


class Contract:
    """P=1 and m, alpha from debt_put/solution.py, all constants exact rationals."""
    def __init__(self, panel):
        self.name = panel
        self.m, self.alpha = {"A":(2,I(4,5)), "B":(5,I(3,5))}[panel]
        self.s = sigma*I(self.m).sqrt()
        _,_,(_,j0),(_,jR) = self.resolvent(zero)
        self.q = self.hit(zero,zero)[1]/self.hit(zero,R)[1]
        den = 1+kappa+self.alpha*jR/self.m
        disc = exp(-R*self.m)
        def terms(y):
            cR = y/self.m
            K = (1-tax)*R*y + (1-y)*(1-disc)/self.m
            D = (1-y)*disc/self.m
            barrier = (K*kappa/r+D*j0+cR*jR)/den
            return barrier,K,D
        u = self.alpha*terms(zero)[0]-self.q*disc
        v = self.alpha*terms(one)[0]-1
        check(0 < self.q.lo <= self.q.hi < S and u.lo>0 and v.hi<0,"interior coupon")
        self.y = u/(u-v)
        self.B,self.K,self.D = terms(self.y)
        self.Q = self.q*self.D
        check(self.B.lo>0 and self.D.lo>0 and self.Q.lo>0, "positive coefficients")
        self.cd,self.pd,self.dc,self.dp = self.channels(d.lo,d.hi)
        check(self.dc.lo>0 and self.dp.hi<0, "rest slopes")

    def hit(self,x,q):
        Z,s = z(q),self.s
        u = x/s
        l = exp(-(a+Z)*x)*cdf(Z*s-u)
        h = exp(-(a-Z)*x)*cdf(-Z*s-u)
        w = exp(-(u+a*s)*(u+a*s)/2-q*self.m)
        return l+h,-(a+Z)*l-(a-Z)*h-2*PHI0*w/s

    def resolvent(self,x):
        L = exp(-kappa*x)
        lx = -kappa*L
        hr,hrx = self.hit(x,r)
        def kernel(q):
            h,hx = self.hit(x,q)
            u = exp((r-q)*self.m)
            return (h-L+u*(L-hr))/(r-q), (hx-lx+u*(lx-hrx))/(r-q)
        return L,lx,kernel(zero),kernel(R)

    @lru_cache(None)
    def channels(self,lo,hi):
        if hi<=0:
            return zero,one,zero,zero
        check(lo>=0,"nonnegative bin")
        x = I.raw(lo,hi)
        L,lx,(v0,u0),(vR,uR) = self.resolvent(x)
        e = self.B*exp(x)-self.K/r+(self.K/r-self.B)*L-self.D*v0+self.Q*vR
        ex = self.B*exp(x)+(self.K/r-self.B)*lx-self.D*u0+self.Q*uR
        f,fx = self.hit(x,zero)
        g,gx = self.hit(x,R)
        return (e/(self.B+e),(f-self.q*g)/(1-self.q),
                self.B*ex/((self.B+e)*(self.B+e)),(fx-self.q*gx)/(1-self.q))

    def critical(self):
        l = 1+beta*self.dc
        gc = (l+eps)/(-self.dp)
        gs = (l+eps-step*eps*l)/(-self.dp)
        # 4+2*h*trace+h^2*det is lowest at G=0.
        check((4-2*step*(l+eps)+step*step*eps*l).lo>0,"negative-one endpoint")
        return dict(continuous=bounds(gc),sampled=bounds(gs))


def certify(contract):
    # Piecewise interval verification of positive damping, and of the sign
    # of the primitive of damping. The chosen radii are in offsets from d.
    low,cut,window = ((I(12,10), I(1), (179,181)) if contract.name=="A"
                      else (I(195,100), I(3,2), (329,331)))
    threshold = ((1+eps)*d+beta*contract.cd)/(1-contract.pd)
    high = threshold
    check((I(window[0],100)-threshold-2*(1+eps)*I(1,100)/(1-contract.pd)).lo>0,
          "depth 0.01 at comparison window")
    z0 = cut/contract.s+a*contract.s
    tail = 1+eps-low*2*PHI0*exp(-z0*z0/2)/(contract.s*(1-contract.q))
    check(z0.lo>0 and tail.lo>0,"positive tail damping")
    f_bins,sign_bins = [],[]
    def damping(lo,hi,g):
        _,_,c,p = contract.channels(lo,hi)
        return 1+eps+beta*c+g*p

    def inspect(lo,hi):
        check(hi-lo>S//10**9,"unresolved damping interval")
        en = damping(lo,hi,low)
        if en.lo>0:
            f_bins.append(en.lo)
            return
        mid=(lo+hi)//2
        inspect(lo,mid)
        inspect(mid,hi)
    for j in range(256):
        inspect(j*cut.lo//256,(j+1)*cut.lo//256)

    def sign(lo,hi):
        check(hi-lo>S//10**9,"unresolved primitive interval")
        if lo==0:
            # F(-d)=0 by the choice of threshold. Show F increases on
            # the first positive-length interval adjoining the boundary.
            value = zero if hi-lo>S//100 else damping(lo,hi,high)
        elif lo<=d.lo<=hi:
            value = zero if hi-lo>S//100 else -damping(lo,hi,high)
        else:
            cl,pl,_,_ = contract.channels(lo,lo)
            ch,ph,_,_ = contract.channels(hi,hi)
            # C increases, P decreases by the argument in README.md.
            x = I.raw(lo,hi)-d
            F = ((1+eps)*x + beta*(I.raw(cl.lo,ch.hi)-contract.cd)
                 +high*(I.raw(ph.lo,pl.hi)-contract.pd))
            value = F if hi<d.lo else -F
        if value.lo>0:
            sign_bins.append(value.lo)
            return
        mid=(lo+hi)//2
        sign(lo,mid)
        sign(mid,hi)
    left,right = I(33,100),I(35,100)
    sign(0,d.lo)
    sign(d.lo,(d+right).hi)
    left_upper = eps*(left*left/2+beta*contract.cd*left)
    # Monotone left-endpoint sum for the equity contribution.
    points = [d+right*j/16 for j in range(16)]
    check(all(t.lo==t.hi for t in points),"endpoint arithmetic")
    integral = (right/16)*sum(contract.channels(t.lo,t.hi)[0]-contract.cd for t in points)
    right_lower = eps*(right*right/2+beta*integral)
    check(left_upper.hi<right_lower.lo,"energy separation")
    return dict(panel=contract.name, scale=S, q=bounds(contract.q), coupon=bounds(R*contract.y),
                barrier=bounds(contract.B), critical=contract.critical(), rest=[bounds(v) for v in
                (contract.cd,contract.pd,contract.dc,contract.dp)], recover_gain_max=low.hi,
                cut=cut.hi, tail_damping_lower=tail.lo, bins=len(f_bins),
                min_damping_lower=min(f_bins), crossing_above=bounds(threshold),
                crossing_depth_hundredth_from=window[0]*S//100,
                sign_bins=len(sign_bins), sign_slack=min(sign_bins),
                potential_left_upper=left_upper.hi,potential_right_lower=right_lower.lo)


if __name__=="__main__":
    rows = {}
    for name in ("A","B"):
        row = rows[name] = certify(Contract(name))
        print(name, row, flush=True)
    (HERE/"continuous.json").write_text(json.dumps(rows, indent=2)+"\n")
