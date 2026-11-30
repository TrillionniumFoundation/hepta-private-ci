"""Power the true Jacobian only on a stationary nonlinear operating point."""
import json
import time
import numpy as np
from scipy.linalg import expm,expm_frechet
from scipy.optimize import root
from threadpoolctl import threadpool_limits
from model import ScalarCell,Observer


def step(geom,x,raw,gain,derivatives=False,freeze_mu_state=False):
    p=x[:12]; mark=x[12]; quote=x[13:]
    mass=p.sum(); f=1-mass
    signal=np.tanh(raw+.10*mark+.25*f)
    wall=np.log1p(geom.g*signal)
    center=geom.x@p/mass
    strength=np.tanh(quote/20)
    force=strength[0]*(.30-center)-strength[1]
    mu=geom.base-.7*signal+gain*force+(mark-wall)/.25
    A=.25*geom.generator(mu,False)
    if derivatives:
        trans,dt=expm_frechet(A,.25*geom.generator(mu,True))
    else:
        trans=expm(A)
    new_p=p@trans[1:,1:]+f*geom.reset
    qt=geom.quote+signal*geom.slope
    out=np.r_[new_p,wall,new_p@qt]
    if not derivatives:return out
    d=np.eye(17)
    dp=d[:12]; dm=d[12]; dq=d[13:15]
    df=-dp.sum(axis=0)
    ds=(1-signal**2)*(d[15]+.1*dm+.25*df)
    dw=geom.g*ds/(1+geom.g*signal)
    dc=(geom.x-center)@dp/mass
    dst=(1-strength**2)[:,None]*dq/20
    dforce=dst[0]*(.30-center)-strength[0]*dc-dst[1]
    dmu=-.7*ds+gain*dforce+d[16]*force+(dm-dw)/.25
    if freeze_mu_state:dmu[:15]=0
    pj=trans[1:,1:].T@dp+np.outer(p@dt[1:,1:],dmu)+np.outer(geom.reset,df)
    qj=qt.T@pj+np.outer(new_p@geom.slope,ds)
    return out,np.vstack([pj,dw,qj])


def eq(geom,raw):
    model=ScalarCell()
    x=np.r_[model.p,model.mark,model.q]
    # Warm starts come from genuine nonlinear states.
    for _ in range(64): x=step(geom,x,raw,geom.gain)
    def residual(s):
        y,j=step(geom,s,raw,geom.gain,True)
        return y-s,j[:,:15]-np.eye(15)
    sol=root(residual,x,jac=True,tol=1e-12)
    err=max(abs(residual(sol.x)[0]))
    assert err<5e-13 and min(sol.x[:12])>0 and 1-sum(sol.x[:12])>0
    return sol.x,float(err)


def power(j,n):
    aug=np.eye(17);aug[:15]=j
    return np.linalg.matrix_power(aug,n)[:15]


def sparse_path(x,n,raw):
    model=ScalarCell()
    model.p=x[:12].copy();model.f=1-model.p.sum()
    model.mark=x[12];model.q=x[13:].copy()
    for _ in range(n): model.step(raw)
    return np.r_[model.p,model.mark,model.q]


def run():
    model=Observer()
    rows=[]
    for raw in (0.,.45,-.3):
        t=time.perf_counter();x,residual=eq(model,raw);operating=time.perf_counter()-t
        _,j=step(model,x,raw,model.gain,True)
        _,bare=step(model,x,raw,model.gain,True,True)
        rho=max(abs(np.linalg.eigvals(j[:,:15])))
        for n in (16,64,256):
            target=x.copy()
            aug=np.eye(17)
            start=time.perf_counter()
            for _ in range(n):
                target,dj=step(model,target,raw,model.gain,True)
                aug[:15]=dj@aug
            dense_s=time.perf_counter()-start
            start=time.perf_counter()
            _,fresh=step(model,x,raw,model.gain,True)
            exact=power(fresh,n)
            skip_s=time.perf_counter()-start
            frozen=power(bare,n)
            eps=2e-6
            independent=(sparse_path(x,n,raw+eps)-sparse_path(x,n,raw-eps))/(2*eps)
            # Warm-start source state is fixed in every FD and every recurrence.
            rows.append(dict(raw=raw,ticks=n,stationary_residual=residual,
                reference_state=x.tolist(),jacobian_spectral_radius=float(rho),
                max_state_drift=float(max(abs(target-x))),
                jacobian_max_difference=float(abs(exact-aug[:15]).max()),
                independent_raw_abs_difference=float(max(abs(exact[:,15]-independent))),
                exact_equity_raw_sensitivity=float(exact[13,15]),
                frozen_equity_raw_sensitivity=float(frozen[13,15]),
                frozen_vjp_error=float(abs(exact[:,15:]-frozen[:,15:]).max()),
                equilibrium_solve_seconds=operating,iterated_jacobian_seconds=dense_s,
                recomputed_jacobian_power_seconds=skip_s))
    return rows

if __name__=='__main__':
    with threadpool_limits(limits=1):
        rows=run()
    assert max(x['max_state_drift'] for x in rows)<1e-10
    assert max(x['jacobian_max_difference'] for x in rows)<1e-8
    assert max(x['independent_raw_abs_difference'] for x in rows)<1e-5
    print(json.dumps(rows,indent=2))
