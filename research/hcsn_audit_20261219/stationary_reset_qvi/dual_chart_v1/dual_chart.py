"""Invertible active dual-channel chart of the normalized stationary reset QVI.

Coordinates are log(margin), log(decay_rate). These are local operator
coordinates, not proof that one fixed encoder can realize arbitrary targets.
"""
import math
import numpy as np
from scipy.special import lambertw

MINIMUM_Z=0.01
MAXIMUM_Z=20.0
MINIMUM_P=(1+MAXIMUM_Z)*math.exp(-MAXIMUM_Z)
MAXIMUM_P=(1+MINIMUM_Z)*math.exp(-MINIMUM_Z)

class ChartDomainError(ValueError):
    pass

def _pair(value):
    array=np.asarray(value,dtype=float)
    if array.ndim<1 or array.shape[-1]!=2 or not np.isfinite(array).all():
        raise ChartDomainError("Expected finite last-axis pairs")
    return array

def _kernels(z):
    f=np.expm1(-z)+z
    tail=-np.expm1(-z)-z*np.exp(-z)
    small=z<0.1
    if np.any(small):
        t=z[small]
        pf=np.zeros_like(t)
        pt=np.zeros_like(t)
        for k in range(16,1,-1):
            coefficient=(-1.0)**k/math.factorial(k)
            pf=pf*t+coefficient
            pt=pt*t+(k-1)*coefficient
        f=np.array(f,copy=True)
        tail=np.array(tail,copy=True)
        f[small]=t*t*pf
        tail[small]=t*t*pt
    return f,tail

def forward(log_coordinates):
    u=_pair(log_coordinates)
    with np.errstate(over="ignore",under="ignore",invalid="ignore"):
        s=np.exp(u[...,0]);lam=np.exp(u[...,1]);z=s*lam
    if (not np.isfinite(s).all() or not np.isfinite(lam).all()
        or not np.isfinite(z).all() or np.any(s<=0) or np.any(lam<=0)):
        raise ChartDomainError("Coordinate exponentiation must remain finite and positive")
    # Strict numerical domain. Endpoint roundoff may be explicitly rejected;
    # qualification covers the predeclared interior points, without clipping.
    if np.any(z<MINIMUM_Z) or np.any(z>MAXIMUM_Z):
        raise ChartDomainError("Dimensionless margin is outside the supported chart")
    f,tail=_kernels(z);e=np.exp(-z)
    call=f/lam;put=(1+z)*e
    jac=np.empty(u.shape[:-1]+(2,2))
    jac[...,0,0]=s*(-np.expm1(-z))
    jac[...,0,1]=tail/lam
    jac[...,1,0]=-z*z*e
    jac[...,1,1]=-z*z*e
    output=np.stack((call,put),axis=-1)
    if not np.isfinite(output).all() or not np.isfinite(jac).all() or np.any(call<=0):
        raise ChartDomainError("Chart outputs and derivatives must remain finite and interior")
    return {"log_coordinates":u,"margin":s,"decay_rate":lam,"z":z,
            "channels":output,"jacobian":jac,
            "determinant":-z*z*e*call}

def inverse(channels):
    target=_pair(channels)
    call,put=target[...,0],target[...,1]
    if np.any(call<=0) or np.any(put<MINIMUM_P) or np.any(put>MAXIMUM_P):
        raise ChartDomainError("Channels must have positive call and supported interior risk")
    w=lambertw(-put/math.e,k=-1,tol=1e-13)
    if not np.isfinite(w.real).all() or np.any(abs(w.imag)>1e-12):
        raise ChartDomainError("Lower real Lambert branch failed")
    z=-1-w.real
    f,tail=_kernels(z)
    with np.errstate(over="ignore",under="ignore",invalid="ignore",divide="ignore"):
        lam=f/call;s=z/lam
        coordinates=np.stack((np.log(s),np.log(lam)),axis=-1)
    if not np.isfinite(coordinates).all() or np.any(lam<=0) or np.any(s<=0):
        raise ChartDomainError("Inverse coordinates must remain finite and positive")
    actual=forward(coordinates)
    residual=actual["channels"]-target
    if np.any(abs(residual)>1e-12+1e-10*abs(target)):
        raise ChartDomainError("Floating inverse replay exceeded the frozen tolerance")
    d=z*z*np.exp(-z)
    A=s*(-np.expm1(-z));B=tail/lam
    jac=np.empty(target.shape[:-1]+(2,2))
    jac[...,0,0]=1/call
    jac[...,1,0]=-1/call
    jac[...,0,1]=B/(d*call)
    jac[...,1,1]=-A/(d*call)
    if not np.isfinite(jac).all():
        raise ChartDomainError("Inverse derivative is nonfinite")
    return {"channels":target,"log_coordinates":coordinates,"margin":s,
            "decay_rate":lam,"z":z,"lambert_w_minus_one":w.real,
            "jacobian":jac,"replayed_channels":actual["channels"],
            "replay_residual":residual}

def realize_stationary_parameters(margin,decay_rate,state=1.,reset_gap=.8,
                                  diffusion=.6,discount=1.,refractory=.25,event_cost=.2):
    """A scalar physical realization; its reward centre changes with coordinates.

    This proves representability of a stationary cell at a point. An input-
    dependent use is a quasi-stationary basis, not a globally optimal dynamic
    feedback policy with the same underlying reward function.
    """
    s,lam,x,d,sigma,rho,r,K=map(float,
        (margin,decay_rate,state,reset_gap,diffusion,discount,refractory,event_cost))
    if not all(math.isfinite(v) for v in (s,lam,x,d,sigma,rho,r,K)) or min(s,lam,d,sigma,rho,r,K)<=0:
        raise ChartDomainError("Physical realization requires finite positive scales")
    a=rho;mu=.5*sigma*sigma*lam-rho/lam
    b=x-s;H=b+d;q=math.exp(-rho*r);one_minus_q=-math.expm1(-rho*r)
    y=lam*d;chi=y+q*math.exp(-y)
    c=H+mu/rho+rho*K/(a*one_minus_q)-(chi-1)/(lam*one_minus_q)
    parameters={"drift":mu,"diffusion":sigma,"discount":rho,"refractory":r,
                "reset_level":H,"reward_center":c,"reward_slope":a,"event_cost":K}
    if not all(math.isfinite(v) for v in parameters.values()):
        raise ChartDomainError("Physical realization is nonfinite")
    return parameters

