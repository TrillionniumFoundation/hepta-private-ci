"""Stable no-event channel and killed-density replay for the fixed-drift renewal cell.

This handles a known age, not inference about an unobserved age or moving boundary.
"""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
from pathlib import Path
import argparse
import json
import math
import struct

import mpmath as mp
from scipy.special import erfcx, log_ndtr
from scipy.integrate import quad

import renewal_age as old
import hia_q38 as hia

CHECK = old.check
SQ2 = math.sqrt(2.)
Q,S = hia.Q,hia.S
MAIN = "62b3f0118ef7fbd921f901fb93d4c6ac2f5b3aeb"


def log_survival(x, mu, sigma, t):
    """No passage by t, including any atom at infinity. t=0 is exact."""
    CHECK(x>0 and sigma>0 and t>=0, "active interval")
    if not t:
        return 0.
    scale = sigma*math.sqrt(t)
    a = (x+mu*t)/scale
    b = (mu*t-x)/scale
    if a <= 0:
        gap = float(erfcx(-a/SQ2)-erfcx(-b/SQ2))
        CHECK(gap>0, "Mills difference unresolved")
        result = -.5*a*a + math.log(.5*gap)
    else:
        first = float(log_ndtr(a))
        second = (-.5*a*a + math.log(.5*float(erfcx(-b/SQ2))) if b<=0
                  else -2*mu*x/sigma**2 + float(log_ndtr(b)))
        CHECK(second < first, "log survival precision")
        result = first+math.log(-math.expm1(second-first))
    CHECK(math.isfinite(result) and result <= 1e-13, "survival range")
    return min(result,0.)


@dataclass(frozen=True)
class StableAge(old.Model):
    def survival(self,x,u):
        return math.exp(log_survival(x,self.mu,self.sigma,u))

    def no_event(self,age,h,count=1):
        CHECK(math.isfinite(age) and math.isfinite(h) and h>=0 and
              type(count) is int and count>=0, "request")
        x,u,r = self.start(count,age)
        t = u+max(0.,h-r)
        CHECK(.125<=x<=2 and -1<=self.mu<=1 and .2<=self.sigma<=1 and
              .05<=self.dead<=1 and 0<=u<=t<=32, "outside checked domain")
        if t==u:
            return 1.
        change = log_survival(x,self.mu,self.sigma,t) - log_survival(x,self.mu,self.sigma,u)
        CHECK(change<=1e-11, "nonmonotone survival")
        return math.exp(min(change,0.))

    def killed_expect(self, u, fun):
        """Conditional on an active interval starting at reset, for bounded fun."""
        x = self.reset
        CHECK(.125<=x<=2 and -1<=self.mu<=1 and .2<=self.sigma<=1 and 0<=u<=32,
              "integration domain")
        if u==0:
            return fun(x)
        scale = self.sigma*math.sqrt(u)
        a = (x+self.mu*u)/scale
        k = 2*x/scale
        if a<0:
            # Rescale the conditional tail at the absorbing boundary. The
            # factor exp(-a*a/2) cancels before either integral is formed.
            r = max(1.,-a)
            def weighted(v):
                w=v/r
                return (math.exp((a-.5*w)*w)*-math.expm1(-k*w),scale*w)
            cuts = (0.,.25,1.,4.,12.,32.,96.)
        else:
            def weighted(z):
                w = max(0.,z+a)
                return (math.exp(-.5*z*z)*-math.expm1(-k*w),scale*w)
            cuts = tuple(sorted({-min(a,14.),0.,1.,4.,14.}))
        def term(z):
            density,y = weighted(z)
            return 0. if not density else density*fun(y)
        def integral(f):
            return math.fsum(quad(f,left,right,epsabs=2e-15,epsrel=1e-12,limit=250)[0]
                             for left,right in zip(cuts,cuts[1:]))
        normalizer=integral(lambda z:weighted(z)[0])
        CHECK(normalizer>0 and math.isfinite(normalizer), "conditional mass")
        return integral(term)/normalizer


def oracle(x,mu,sig,t):
    x,mu,sig,t=map(mp.mpf,(x,mu,sig,t))
    if not t:
        return mp.mpf(1)
    v=sig*mp.sqrt(2*t)
    return (mp.erfc(-(x+mu*t)/v)-mp.exp(-2*mu*x/sig**2)*mp.erfc((x-mu*t)/v))/2


def write_pair(native,interp,p):
    w=round(p*Q)
    other=Q-w
    weights=((0,0,w*(S//Q),0,0),(0,0,other*(S//Q),0,0))+((0,)*5,)*18
    args=((Q,)+(0,)*31,weights,(0,)*20)
    result=interp.step(*args)
    if native:
        CHECK(native.step(*args)==result, "native vs interpreter")
    CHECK(result[0]==(w,other)+(0,)*18 and not any(result[1]), "mass or residual")
    return w,other


def run(native=None):
    interp=hia.CarryAssembly()
    old_zero=old_bad=old_invalid=old_lost=cases=0
    max_error=max_log=max_killed=max_restart=max_q=0.
    min_log=0.
    h=1/16
    trace=sha256()
    bank=[]
    controls=[]
    with mp.workdps(90):
        grid=product((.125,.25,.5,1.,2.),(-1.,-.75,-.25,0.,.25,.75,1.),
                     (.2,.25,.5,1.),(.015625,.125,.5,1.,2.,4.,8.,12.,16.,24.,31.5))
        for x,mu,sig,u in grid:
            model=StableAge(mu=mu,sigma=sig,reset=x,initial=x)
            prior=old.Model(mu=mu,sigma=sig,reset=x,initial=x)
            age=u+model.dead
            l=log_survival(x,mu,sig,u)
            min_log=min(min_log,l)
            base=oracle(x,mu,sig,u)
            truth=oracle(x,mu,sig,u+h)/base
            p=model.no_event(age,h)
            max_error=max(max_error,float(abs(p-truth)))
            max_log=max(max_log,float(abs(l-mp.log(base))))
            first=prior.survival(x,u)
            if first<=0:
                old_zero+=1
            else:
                baseline=prior.no_event(age,h)
                old_invalid+=int(not 0<=baseline<=1)
                old_bad+=int(abs(baseline-float(truth))>1/Q)
            a=model.no_event(age,h/2)
            b=model.no_event(age+h/2,h/2)
            max_restart=max(max_restart,abs(p-a*b))
            CHECK(model.no_event(u,h,0)==p, "initial vs active clock")
            # Check a conditional propagator using the normalized killed law,
            # integrating future survival, not the log ratio.
            integral=model.killed_expect(u,lambda y:math.exp(log_survival(y,mu,sig,h)))
            max_killed=max(max_killed,abs(p-integral))
            old_lost+=int((x+mu*u)/(sig*math.sqrt(u)) < -12.)
            w,v=write_pair(native,interp,p)
            max_q=max(max_q,float(abs(mp.mpf(w)/Q-truth)))
            trace.update(struct.pack("<4dII",x,mu,sig,u,w,v))
            if x==.125 and mu==-1 and sig==.2 and u in (1.,4.,8.,16.,31.5):
                bank.append(dict(x=x,mu=mu,sigma=sig,active_age=u,survival=math.exp(l),
                                 original=first,forecast=p,integral=integral,
                                 q38=[w*(S//Q),v*(S//Q)]))
            cases+=1
    for count,age,dt in ((1,0.,.25),(7,.125,.125),(2,.125,.25),(0,0.,.125)):
        m=StableAge(mu=-.75,sigma=.2,initial=.125,reset=.125)
        y=m.no_event(age,dt,count)
        controls.append(y)
    CHECK(controls[:2]==[1.,1.] and controls[2]==controls[3]<1, "dead time")
    CHECK(old_zero>0 and old_lost>0 and max_error<1e-10 and max_killed<1e-10 and
          max_restart<1e-12 and max_log<1e-10 and max_q<=.5/Q+1e-10, "tail budget")
    return dict(upstream=MAIN,script=sha256(Path(__file__).read_bytes()).hexdigest(),
                previous=sha256(Path(old.__file__).read_bytes()).hexdigest(),cases=cases,
                horizon=h,mp_digits=90,min_log_survival=min_log,
                prior_nonpositive_denominator=old_zero,prior_positive_out_of_range=old_invalid,
                prior_positive_error_above_1_q24=old_bad,prior_lower_bound_above_12=old_lost,
                max_log_error=max_log,max_forecast_error=max_error,max_restart_gap=max_restart,
                max_integral_gap=max_killed,max_q24_error=max_q,dead_time_controls=controls,
                q38_examples=bank,interpreter_calls=interp.calls,native_calls=native.calls if native else 0,
                trace=trace.hexdigest(),production_admission=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--native",action="store_true")
    args=parser.parse_args()
    print(json.dumps(run(hia.CarryNative() if args.native else None),
                     indent=2,sort_keys=True,allow_nan=False))
