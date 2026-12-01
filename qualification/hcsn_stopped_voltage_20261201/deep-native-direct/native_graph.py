"""Vectorized closed-form equity, debt shortfall and analytic propagation of sensitivities."""
from math import sqrt
import numpy as np
from scipy.special import ndtr,log_ndtr,expit
from native_contract import RolloverCell

CELL=RolloverCell()
C=CELL
BASE_LOSS=(C.amortized+C.terminal-C.recovery_value)/C.face
RATES=np.array([.20,.85])
K=(C.drift+np.sqrt(C.drift**2+2*C.variance*RATES))/C.variance


def intcdf(k,c):
    w=C.width;p=c/w
    if abs(k)<1e-8:return c*ndtr(p)+w*np.exp(-p*p/2)/np.sqrt(2*np.pi)
    z=log_ndtr(p);j=-k*c+(k*w)**2/2+log_ndtr(p-k*w)
    # All registered x/coefficients stay finite; use expm1 with bounded exponents for the difference.
    return -np.exp(z)*np.expm1(j-z)/k


def prices(m,grad=False):
    raw=np.asarray(m,dtype=float);x=np.maximum(raw,0.);active=raw>0
    ep=np.exp(C.neg*x);up=np.zeros_like(x);down=np.zeros_like(x)
    for power,coef in ((1.,C.params.dividend*C.boundary),(0.,C.fixed_cash)):
        ex=np.exp(power*x)
        up+=coef*ex/(C.pos-power);down-=coef*ex*np.expm1((C.neg-power)*x)/(power-C.neg)
    # precalculated constant integrals are independent of margins, including during fitting
    f=[]
    for rate,coef,terms in CONST:
        mass=np.zeros_like(x);slope=np.zeros_like(x)
        for power,center,lconst in terms:
            fac=np.exp(power*x);p=(center-x)/C.width;part=np.exp(power*x+log_ndtr(p))
            up+=coef*fac*intcdf(C.pos-power,center-x)
            down+=coef*(ep*lconst-fac*intcdf(C.neg-power,center-x))
            mass+=part
            if grad:slope+=power*part-np.exp(power*x-p*p/2)/(C.width*np.sqrt(2*np.pi))
        f.append((mass,slope))
    e=np.where(active,(up+down)/(C.scale*C.boundary),0.)
    loss=(C.terminal*f[0][0]-(C.recovery_value-C.amortized)*f[1][0])/C.face
    loss=np.where(active,loss,BASE_LOSS)
    if not grad:return e,loss
    de=np.where(active,(C.pos*up+C.neg*down)/(C.scale*C.boundary),0.)
    dl=np.where(active,(C.terminal*f[0][1]-(C.recovery_value-C.amortized)*f[1][1])/C.face,0.)
    return e,loss,de,dl


CONST=tuple((r,coef,tuple((pow_,center,intcdf(C.neg-pow_,center)) for pow_,center in C._terms(r,C.params.maturity))) for r,coef in ((0.,-C.terminal),(C.q,C.recovery_value-C.amortized)))


def terminal(z,grad=False):
    vals=prices(z,grad);d=z+.20*vals[0]+.30*(BASE_LOSS-vals[1])
    return (d,1+.20*vals[2]-.30*vals[3]) if grad else d


def graph(theta,s,grad=False):
    a,t,b,we,wl=theta;y=prices(a*(s-t),grad);e,l=y[:2];l=l-BASE_LOSS
    eta=b+we*e+wl*l
    # Numerically safe within the common fitted box, exact values in relevant branches.
    sig=expit(eta);z=.04+.76*sig;d,slope=terminal(z,True) if grad else (terminal(z),None)
    lp=-d[:,None]*K[None,:]
    if not grad:return lp
    dh=we*y[2]+wl*y[3]
    cols=np.column_stack([dh*(s-t),-a*dh,np.ones(len(s)),e,l])*(slope*.76*sig*(1-sig))[:,None]
    return lp,-cols[:,None,:]*K[None,:,None]
