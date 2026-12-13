"""Endogenous aggregate recovery and indexed common load extensions."""
from dataclasses import replace
from functools import lru_cache
import numpy as np
from scipy.special import log_ndtr
from .hx import HX


def match(template=None):
    """Force aggregate-debt smooth fit. Alpha is solved, not a free input."""
    if template is None:
        template = HX(m=1.,C=6.39,P=61.68,k=.035)
    p = template
    U = p._pair(p.a,0.,p.h)[2]
    T = p._pair(p.h,0.,p.h)[2]
    S = p.C+p.p-p.w-p.D
    s = (S/(p.h-p.a)+p.D*U+p.w*T)/(.5*p.sigma**2*(1+p.h+p.a)+T/p.m)
    B = (p.L/p.eta+p.D*p._pair(p.a,0.)[2]+(p.w-s/p.m)*p._pair(p.h,0.)[2])*p.l1/p.delta
    if not (B>=s>0 and min(p.w,p.p)>=s/p.m and p.p-s/p.m+(1-p.tax)*p.C>=p.delta*B
            and p.p-s/p.m+p.C >= (p.q-p.r+p.delta)*s):
        raise ValueError("Outside the sufficient dual-contact domain")
    return replace(p,alpha=s/B)


@lru_cache(maxsize=128)
def _tails(p):
    return p._pair(p.a,0.,p.h)[2:]+p._pair(p.h,0.,p.h)[2:]


def debt(p,x):
    """Aggregate debt, log-margin derivative and no-default benchmark.

    Non-matched recovery generally gives a kink. At zero return the right slope.
    """
    x=np.asarray(x,dtype=float)
    if not np.all(np.isfinite(x)):
        raise ValueError("Non-finite log-margin")
    t=np.maximum(0,x)
    s=p.alpha*p.B
    S=p.C+p.p-p.w-p.D
    U,Ub = p._pair(p.a,t,p.h)[2:]
    T,Tb = p._pair(p.h,t,p.h)[2:]
    U0,Ub0,T0,Tb0=_tails(p)
    g=p.h+p.a
    eta=p.h-p.a
    decay=np.exp(-g*t)
    forward=S/eta+p.D*U+p.J*T
    back = (-S*np.expm1(-g*t)/g+p.D*(decay*Ub0-Ub)+p.J*(decay*Tb0-Tb)
            -decay*(S/eta+p.D*U0+p.J*T0))
    A=s*decay+(forward+back)/(p.h*p.sigma**2)
    Ax=-g*s*decay+(eta*forward-g*back)/(p.h*p.sigma**2)
    stop=s*np.exp(np.minimum(0,x))
    return np.where(x<=0,stop,A), np.where(x<0,stop,Ax), S/p.q


@lru_cache(maxsize=128)
def _check(p):
    if abs(debt(p,0.)[1]-p.alpha*p.B)>1.e-9*p.B:
        raise ValueError("Aggregate smooth fit needed, use match()")


def contact_channels(p,x):
    """Equity/B and aggregate credit loss / aggregate no-default debt."""
    _check(p)
    A,Ax,Ainf=debt(p,x)
    E,Ex=p.raw(x)[:2]
    return E/p.B,1-A/Ainf,Ex/p.B,-Ax/Ainf


def indexed(template, drift, vol, corr, *, rematch=False):
    """Numeraire reduction for a common proportional geometric load."""
    p=template
    if not (-1<=corr<=1 and vol>=0 and p.r>drift):
        raise ValueError("Invalid indexed-load parameters")
    s2=(p.sigma-vol)**2+2*p.sigma*vol*(1-corr)
    if s2<=0:
        raise ValueError("The deterministic ratio requires a different solution")
    reduced = replace(p,r=p.r-drift,sigma=np.sqrt(s2))
    return match(reduced) if rematch else reduced


def original_hit(template, reduced, drift, vol, x):
    """First-hit law in the original measure, distinct from load-weighted F."""
    p=template
    t=np.maximum(0.,np.asarray(x,dtype=float))
    a=(p.r-p.delta-drift-.5*(p.sigma**2-vol**2))/reduced.sigma**2
    u=reduced.u
    return np.exp(log_ndtr(-t/u-a*u))+np.exp(-2*a*t+log_ndtr(-t/u+a*u))
