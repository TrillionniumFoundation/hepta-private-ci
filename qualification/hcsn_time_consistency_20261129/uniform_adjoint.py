"""Duality and two-segment BPTT for the capped row-vector transport."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import tempfile

import numpy as np
from scipy.special import gammaln, gammainc
from scipy.stats import poisson
from threadpoolctl import threadpool_limits

from uniformization_control import compile_action, rates


def coefficients(k,mu,dt):
    down,stay,up,dd,ds,du,start = rates(k,mu)
    omega=-min(stay)*(1+1e-12)
    lam=omega*dt
    degree=max(1,int(poisson.isf(1e-13,lam)))
    while gammainc(degree+1,lam)>1e-13:
        degree+=1
    m=np.arange(degree+1)
    w=np.exp(-lam+m*math.log(lam)-gammaln(m+1))
    w[-1]=gammainc(degree,lam)
    return w,[down/omega,1+stay/omega,up/omega,dd/omega,ds/omega,du/omega]


def kernel(action, state, theta, dt, *, reverse=False):
    k=len(state)-1
    w, arr = coefficients(k,theta,dt)
    if reverse:
        down,stay,up = arr[:3]
        zero=np.zeros_like(state)
        arr=[np.r_[0,up[:-1]],stay,np.r_[down[1:],0.],zero,zero,zero]
    val, der = np.empty_like(state),np.empty_like(state)
    action(len(state),len(w)-1,w,*arr,state,val,der,np.empty(len(state)*4))
    return val,der


def test_case(action,k):
    rng=np.random.default_rng(73000+k)
    state=rng.uniform(.1,1.,k+1)
    state/=state.sum()
    q=rng.normal(size=k+1)
    q/=np.linalg.norm(q)
    q2=rng.normal(size=k+1)
    q2/=np.linalg.norm(q2)
    directions=np.r_[.35,-.19]
    # Piecewise drift depends on an earlier state, exercising the chain rule
    # through both the persistent population and a firing-driven control path.
    def loss(state,theta):
        v,d1=kernel(action,state,theta[0],.4)
        m2=theta[1]+.6*np.tanh(v[0])
        u,d2=kernel(action,v,m2,.6)
        cost=float(q@u + .1*np.sin(q2@v))
        a,unused=kernel(action,q,m2,.6,reverse=True)
        grad2=float(q@d2)
        a+=.1*np.cos(q2@v)*q2
        a[0]+=.6*(1-np.tanh(v[0])**2)*grad2
        grad1=float(a@d1)
        adj,_=kernel(action,a,theta[0],.4,reverse=True)
        return cost,adj,np.array([grad1,grad2])
    theta=np.array([.2,-.28])
    val,dx,dtheta=loss(state,theta)
    u=rng.normal(size=k+1)
    u-=u.mean()
    u/=np.linalg.norm(u)
    h=2e-5
    f=lambda s:loss(state+s*h*u,theta+s*h*directions)[0]
    fd=(f(-2)-8*f(-1)+8*f(1)-f(2))/(12*h)
    analytic=float(dx@u+dtheta@directions)
    a,_=kernel(action,state,.05,.25)
    b,_=kernel(action,q,.05,.25,reverse=True)
    return dict(atoms=k,objective=val,drift_grad=dtheta.tolist(),mixed_direction=analytic,
                four_point_difference=float(fd),abs_direction_error=abs(analytic-fd),
                adjoint_duality_residual=float(abs(a@q-state@b)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    with tempfile.TemporaryDirectory() as temp,threadpool_limits(limits=1):
        kernel_fn,_=compile_action(temp)
        rows=[test_case(kernel_fn,k) for k in (12,48,96,192)]
    assert max(r['abs_direction_error'] for r in rows)<2e-8
    assert max(r['adjoint_duality_residual'] for r in rows)<1e-12
    files=('uniform_adjoint.py','uniformization_control.py','tridiagonal_action.c','grid_clock.py')
    with parser.parse_args().output.open('x') as stream:
        json.dump({'source_sha256':{k:hashlib.sha256(Path(__file__).with_name(k).read_bytes()).hexdigest() for k in files},
                   'rows':rows},stream,indent=2,allow_nan=False)
        stream.write('\n')
