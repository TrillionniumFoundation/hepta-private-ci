"""Deterministic two-interval derivative check independent of the GRID targets."""
import json
import math
from pathlib import Path
import sys

import numpy as np
import torch
import frozen


def phi(x):
    return (-.5*x.square()).exp()/math.sqrt(2*math.pi)


def Phi(x):
    return .5*torch.erfc(-x/math.sqrt(2))


def geometry(a):
    x,b,mu,sig,t,r=a
    d=b-x
    m=x+mu*t
    scale=sig*t.sqrt()
    return m,scale,d,(b-m)/scale,(2*d*mu/sig.square()).exp()


def quadrature(a,n):
    # One atom for a hit. Otherwise integrate the endpoint density, killed at b.
    m,s,d,q,image=geometry(a)
    pts,wts=map(torch.as_tensor,np.polynomial.legendre.leggauss(n))
    lo=-10.
    length=q-lo
    assert (length>0).all()
    z=lo+.5*length[...,None]*(pts+1.)
    bridge=(-2*(d/s)[...,None]*(q[...,None]-z)).exp()
    cont=wts*.5*length[...,None]*phi(z)*(1.-bridge)
    atom=Phi(-q)+image*Phi(q-2*d/s)
    cat=lambda u,v:torch.cat((u[...,None],v),dim=-1)
    prob=cat(atom,cont)
    assert (prob.sum(-1)-1).abs().max()<2e-11
    return prob,cat(q+.5,z),cat(.5+torch.zeros_like(q),.5*(1.+bridge))


def second(a,v,h):
    _,b,mu,sig,t,r=a
    return .27*v.tanh()+.03*h, b+.055, .65*mu+.3*h-.15*v.tanh(), .91*sig,.7*t,r


def first_cost(h,v):
    return .4*h+.12*v+.08*v.square()


def coeff(h,v):
    return 1.2+.1*h, .5+.04*v.tanh(), .18+.16*h, .06+.09*v.tanh().square()


def conditional_cost(a,h,v):
    # The first three moments of the truncated normal follow by integration by parts.
    m,s,d,q,image=geometry(a)
    def truncated(M,Q):
        c,z=Phi(Q),phi(Q)
        return c,M*c-s*z,(M.square()+s.square())*c-s*(2*M+s*Q)*z
    surv,one,two=[j-image*k for j,k in zip(truncated(m,q),truncated(m+2*d,q-2*d/s))]
    hit,p0,p1,p2=coeff(h,v)
    return hit*(1-surv)+p0*surv+p1*one+p2*two


def expected(a,n):
    weights,z,_=quadrature(a,n)
    m,s,_,_,_=geometry(a)
    v=torch.cat((a[-1][None],(m+s*z)[1:]))
    h=torch.zeros_like(v)
    h[0]=1
    return weights@(first_cost(h,v)+conditional_cost(second(a,v,h),h,v))


def representation(a,n,interval):
    def kernel(par):
        with torch.no_grad():
            w,z,u=quadrature(par,n)
        # Representatives of (H,V), weighted by the physical joint law.
        result=interval(*(p[...,None] for p in par),gaussian=z,uniform=u)
        h=result.hit.double()
        assert h[...,0].eq(1).all() and h[...,1:].eq(0).all()
        return w,h,result.voltage,result.log_hit_mass
    w,h,v,g=kernel(a)
    W,H,V,G=kernel(second(a,v,h))
    hit,p0,p1,p2=(z[:,None] for z in coeff(h,v))
    tail=H*hit+(1-H)*(p0+p1*V+p2*V.square())
    total=first_cost(h,v)[:,None]+tail
    weights=w[:,None]*W
    path=(weights*total).sum()
    corrected=path+(weights*(total.detach()*(g-g.detach())[:,None]+tail.detach()*(G-G.detach()))).sum()
    return corrected,path


def check(values,interval):
    p=torch.tensor(values,requires_grad=True)
    a=tuple(p.unbind())
    ref=expected(a,96)
    rep,path=representation(a,64,interval)
    grad=lambda f:torch.autograd.grad(f,p,retain_graph=True)[0]
    u,v,r=map(grad,(ref,rep,path))
    with torch.no_grad():
        delta=torch.eye(6)*1e-5
        fd=torch.stack([(expected(tuple(p+d),96)-expected(tuple(p-d),96))/2e-5 for d in delta])
    err=lambda a,b:float((a-b).detach().abs().max())
    row=dict(parameters=values,moment=float(ref.detach()),analytic=u.tolist(),
             corrected=v.tolist(),omit_score=r.tolist(),central=fd.tolist(),
             moment_error=err(ref,rep),gradient_error=err(u,v),
             omitted_error=err(u,r),central_error=err(u,fd))
    assert row['moment_error']<1e-10 and row['gradient_error']<1e-8
    assert row['central_error']<5e-8 and row['omitted_error']>.05
    return row


def run(entry):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    frozen.load(entry)
    from frozen_backend.sampled_hepta_torch_logmass_v5 import sample_interval
    cases=[(.075,.56,.25,.52,.72,0.),
           (-.12,.6,-.22,.63,1.05,.08),
           (.24,.42,.65,.48,.68,-.03),
           (.11,.82,.03,.5,1.24,.15)]
    print(json.dumps([check(x,sample_interval) for x in cases],allow_nan=False))


if __name__=='__main__':
    run(Path(sys.argv[1]))
