"""Stable log-output coordinates for the normalized active QVI dual chart.

Outputs are (log Call, logit SmoothRisk); they are internal coordinates.
No raw sigmoid, exp(log Call), physical threshold extension or optimal dynamic
policy is implied. The real inverse is globally 3-Lipschitz in these coordinates.
"""
import math
import numpy as np

BISECTION_ITERATIONS=64
SERIES_CUTOFF=math.log(0.1)
SERIES_DEGREE=18
LOG_TWO=math.log(2.0)
REPLAY_ATOL=1e-10
REPLAY_RTOL=1e-12

class DomainError(ValueError):
    pass

def _pair(value):
    a=np.asarray(value,dtype=np.float64)
    if a.ndim<1 or a.shape[-1]!=2 or not np.isfinite(a).all():
        raise DomainError("Expected finite last-axis coordinate pairs")
    return a

def _horner(z,coefficients):
    answer=np.zeros_like(z)
    for coefficient in reversed(coefficients):
        answer=answer*z+coefficient
    return answer

def _log_softplus(value):
    value=np.asarray(value,dtype=float)
    flat=value.reshape(-1);answer=np.empty_like(flat)
    tiny=flat < -36.0
    # |log(softplus(x))-x| < exp(x)/2 here; below binary64 roundoff
    # on this scale. This avoids first forming an underflowing softplus.
    answer[tiny]=flat[tiny]
    x=flat[~tiny]
    answer[~tiny]=np.log(np.maximum(x,0.)+np.log1p(np.exp(-abs(x))))
    return answer.reshape(value.shape)

def _primitives(log_z):
    q=np.asarray(log_z,dtype=float)
    if not np.isfinite(q).all():
        raise DomainError("Dimensionless log margin is nonfinite")
    f=q.reshape(-1)
    small=f<=SERIES_CUTOFF
    values={name:np.empty_like(f) for name in
            ("log_f","log_g","alpha","beta","omega","risk_logit")}
    with np.errstate(over="ignore",under="ignore",invalid="ignore",divide="ignore"):
        z=np.exp(f[small])
        # F(z)/z^2, [1-(1+z)e^-z]/z^2 and [1-e^-z]/z.
        hf=_horner(z,[(-1.)**k/math.factorial(k+2) for k in range(SERIES_DEGREE+1)])
        ht=_horner(z,[(-1.)**k*(k+1)/math.factorial(k+2) for k in range(SERIES_DEGREE+1)])
        hd=_horner(z,[(-1.)**k/math.factorial(k+1) for k in range(SERIES_DEGREE+1)])
        # g(z)=z-log(1+z); g(z)/z^2 has a different Taylor series.
        hg=_horner(z,[(-1.)**k/(k+2) for k in range(SERIES_DEGREE+1)])
        values["log_f"][small]=2*f[small]+np.log(hf)
        values["log_g"][small]=2*f[small]+np.log(hg)
        values["alpha"][small]=hd/hf
        values["beta"][small]=ht/hf
        values["omega"][small]=(1+z)*ht
        log_tail=2*f[small]+np.log(ht)
        values["risk_logit"][small]=-np.exp(values["log_g"][small])-log_tail

        z=np.exp(f[~small])
        e=np.exp(-z)
        F=z+np.expm1(-z)
        G=z-np.log1p(z)
        tail=-np.expm1(-z)-z*e
        values["log_f"][~small]=np.log(F)
        values["log_g"][~small]=np.log(G)
        values["alpha"][~small]=(z/F)*(-np.expm1(-z))
        values["beta"][~small]=tail/F
        values["omega"][~small]=(1+1/z)*(tail/z)
        values["risk_logit"][~small]=-G-np.log(tail)
    if not all(np.isfinite(v).all() for v in values.values()):
        raise DomainError("Derived log-domain primitive is outside floating range")
    if (np.any(values["alpha"]<=0) or np.any(values["beta"]<0)
        or np.any(values["omega"]<=0)):
        raise DomainError("Derived derivative ratios are outside floating domain")
    return {key:value.reshape(q.shape) for key,value in values.items()}

def forward(log_coordinates):
    uv=_pair(log_coordinates)
    with np.errstate(over="ignore",invalid="ignore"):
        q=uv[...,0]+uv[...,1]
    p=_primitives(q)
    with np.errstate(over="ignore",invalid="ignore",divide="ignore"):
        channels=np.stack((p["log_f"]-uv[...,1],p["risk_logit"]),axis=-1)
        jac=np.empty(uv.shape[:-1]+(2,2))
        jac[...,0,0]=p["alpha"];jac[...,0,1]=p["beta"]
        jac[...,1,0]=-1/p["omega"];jac[...,1,1]=-1/p["omega"]
    if not np.isfinite(channels).all() or not np.isfinite(jac).all():
        raise DomainError("Forward log coordinates or derivatives are nonfinite")
    return {"log_coordinates":uv,"log_channels":channels,"log_z":q,
            "jacobian":jac,**p}

def inverse(log_channels):
    target=_pair(log_channels)
    xi,eta=target[...,0],target[...,1]
    log_ell=_log_softplus(-eta)
    # g(z)<=min(z,z^2/2), g(z)>=z^2/[2(1+z)] provide real brackets.
    lo=np.maximum(log_ell,0.5*(log_ell+LOG_TWO))
    upper_root_term=0.5*(log_ell+np.logaddexp(log_ell,LOG_TWO))
    hi=np.logaddexp(log_ell,upper_root_term)
    initial_lo,initial_hi=lo.copy(),hi.copy()
    lower_value=_primitives(lo)["log_g"]
    upper_value=_primitives(hi)["log_g"]
    allowance=32*np.finfo(float).eps*(1+abs(log_ell))
    if (not np.isfinite(log_ell).all() or np.any(lo>hi)
        or np.any(lower_value-log_ell>allowance)
        or np.any(log_ell-upper_value>allowance)):
        raise DomainError("Log-root bracket failed the floating residual check")
    for _ in range(BISECTION_ITERATIONS):
        middle=lo+0.5*(hi-lo)
        below=_primitives(middle)["log_g"]<log_ell
        lo=np.where(below,middle,lo)
        hi=np.where(below,hi,middle)
    q=lo+0.5*(hi-lo)
    p=_primitives(q)
    residual=p["log_g"]-log_ell
    if np.any(abs(residual)>64*np.finfo(float).eps*(1+abs(log_ell))):
        raise DomainError("Log-root residual exceeds the frozen numerical allowance")
    with np.errstate(over="ignore",invalid="ignore"):
        v=p["log_f"]-xi;u=q-v
        coordinates=np.stack((u,v),axis=-1)
        jac=np.empty(target.shape[:-1]+(2,2))
        jac[...,0,0]=1.;jac[...,1,0]=-1.
        jac[...,0,1]=p["beta"]*p["omega"]
        jac[...,1,1]=-p["alpha"]*p["omega"]
    if not np.isfinite(coordinates).all() or not np.isfinite(jac).all():
        raise DomainError("Inverse log coordinates or derivatives are nonfinite")
    # A well-resolved internal q does not ensure that returned u+v preserves it:
    # large opposing u,v can cancel after binary64 rounding. Check the actual API.
    replay=forward(coordinates)
    replay_error=replay["log_channels"]-target
    replay_tolerance=REPLAY_ATOL+REPLAY_RTOL*abs(target)
    coordinate_sum_error=replay["log_z"]-q
    if (np.any(abs(replay_error)>replay_tolerance)
        or np.any(abs(coordinate_sum_error)>REPLAY_ATOL+REPLAY_RTOL*abs(q))):
        raise DomainError("Returned inverse coordinates fail forward replay precision")
    return {"log_channels":target,"log_coordinates":coordinates,"log_z":q,
            "jacobian":jac,"log_ell":log_ell,"log_root_residual":residual,
            "initial_lower":initial_lo,"initial_upper":initial_hi,
            "final_lower":lo,"final_upper":hi,
            "replayed_log_channels":replay["log_channels"],
            "replay_error":replay_error,"replay_tolerance":replay_tolerance,
            "coordinate_sum_error":coordinate_sum_error,
            "bisection_iterations":np.full(q.shape,BISECTION_ITERATIONS,dtype=np.int64),
            **p}

