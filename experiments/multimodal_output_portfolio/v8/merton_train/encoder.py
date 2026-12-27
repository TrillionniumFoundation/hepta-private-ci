"""Continuous four-way feedback, candidate and actual policy sensitivities."""
from dataclasses import dataclass
from itertools import combinations,product
from pathlib import Path
import sys

import numpy as np
from scipy.special import softmax

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'merton'))
import flow

P=8
Q=np.array(flow.COV)/100.
FLOOR=np.array(flow.FLOOR)/flow.S
I=np.arange(3)
B0,A0=map(np.stack,zip(*(flow.faces(i) for i in I)))
A0=A0*100.
FREE=np.array([[i in cell for i in range(4)]
               for k in range(1,5) for cell in combinations(range(4),k)])
CENTROID=FREE/FREE.sum(1)[:,None]
TRUE=np.array([.36,-.42,.19,.38,-.43,.31,-.25,.23])
WALSH=np.array(list(product((-1.,1.),repeat=4)))


def features(x):
    a,b,c,d=x.T
    return np.stack((a,b,c,d,a*c,a*d,b*c,b*d),1)


@dataclass
class System:
    p: np.ndarray
    x: np.ndarray
    mu: np.ndarray
    rate: np.ndarray
    jump: np.ndarray
    scale: np.ndarray
    terminal: np.ndarray
    dz: np.ndarray


def encode(theta,observations):
    dz=features(observations)
    z=theta*dz
    if np.max(np.abs(z))>1.+1e-12:
        raise ValueError('encoder must stay inside the calibrated box')
    n=len(z)
    p=softmax(np.c_[1.5*z[:,:2],np.zeros(n)],axis=1)
    initial=.15*z[:,2]
    mu=np.tile(np.array(flow.RET)/100.,(n,1,1))
    mu[:,0,2]+=.22*z[:,3]
    rate=np.tile(np.array(flow.RATES)/100.,(n,1,1))
    jump=np.tile(np.array(flow.JUMP)/100.,(n,1,1,1))
    ratio=np.exp(.65*z[:,4])
    rate[:,0,1]*=ratio
    jump[:,0,1]*=ratio[:,None]
    jump[:,1,0,3]+=.08*z[:,5]
    scale=np.ones((n,3))
    scale[:,2]=np.exp(.65*z[:,6])
    terminal=np.tile(np.asarray(flow.START)/flow.U,(n,1))
    terminal[:,1]*=np.exp(.20*z[:,7])
    low=rate+.05*jump.sum(-1)+.8*jump.min(-1)
    assert (low[:,~np.eye(3,dtype=bool)]>0).all()
    return System(p,initial,mu,rate,jump,scale,terminal,dz)


def best(env,u,fixed=None):
    assert np.min(u)>0
    ratios=u[:,None,:]/u[:,:,None]
    price=env.mu-np.einsum('nijk,nij->nik',env.jump,ratios)
    normalized=price/env.scale[:,:,None]
    if fixed is not None:
        # Smooth extension on a known active face for a switch-resolved segment.
        coeff=A0[I[None,:],fixed]
        action=B0[I[None,:],fixed]+np.einsum('nijk,nik->nij',coeff,normalized)
        return action,coeff/env.scale[:,:,None,None],fixed
    # Test stationarity on all 15 faces. Free coordinates share one
    # Lagrange multiplier; pinned coordinates must not have smaller cost.
    actions=B0+np.einsum('ifak,nik->nifa',A0,normalized)
    grad=np.einsum('ijk,nifk->nifj',Q,actions)-normalized[:,:,None,:]
    multiplier=np.einsum('nifk,fk->nif',grad,CENTROID)
    valid=(actions>=FLOOR-1e-11).all(-1)&(grad>=multiplier[...,None]-1e-11).all(-1)
    assert valid.any(2).all()
    face=valid.argmax(2)
    ids=(np.arange(len(u))[:,None],I[None,:],face)
    a=actions[ids]
    tangent=A0[I[None,:],face]/env.scale[:,:,None,None]
    return a,tangent,face


def matrix(env,a):
    qa=np.einsum('ijk,nik->nij',Q,a)*env.scale[:,:,None]
    A=env.rate+np.einsum('nijk,nik->nij',env.jump,a)
    A[:,I,I]=np.sum((.5*qa-env.mu)*a,axis=2)-env.rate.sum(2)
    return A,qa


def initial(env,truth):
    state=np.zeros((len(env.p),2,3,1+P))
    state[:,0,:,0]=env.terminal
    state[:,0,1,8]=.20*env.terminal[:,1]*env.dz[:,7]
    state[:,1,:,0]=truth.terminal
    return state


def action_sensitivity(env,U,a,tangent,qa):
    u=U[:,:,0]
    du=U[:,:,1:]
    R=u[:,None,:]/u[:,:,None]
    dR=(du[:,None,:,:]-R[...,None]*du[:,:,None,:])/u[:,:,None,None]
    dpi=-np.einsum('nijk,nijp->nikp',env.jump,dR)
    dpi[:,0,2,3]+=.22*env.dz[:,3]
    dpi[:,0,:,4]-=env.jump[:,0,1,:]*(R[:,0,1]*.65*env.dz[:,4])[:,None]
    dpi[:,1,3,5]-=R[:,1,0]*.08*env.dz[:,5]
    dpi[:,2,:,6]-=qa[:,2,:]*(.65*env.dz[:,6])[:,None]
    return np.einsum('nijk,nikp->nijp',tangent,dpi)


def rhs(env,truth,state,fixed=None):
    U,W=state[:,0],state[:,1]
    u,w=U[:,:,0],W[:,:,0]
    a,tangent,_=best(env,u,fixed)
    A,qa=matrix(env,a)
    dU=A@U
    # Envelope: hold the current action fixed. Columns 1..8 are tangents.
    dU[:,0,4]-=u[:,0]*a[:,0,2]*.22*env.dz[:,3]
    dU[:,0,5]+=.65*env.dz[:,4]*(A[:,0,1]*u[:,1]-env.rate[:,0,1]*u[:,0])
    dU[:,1,6]+=.08*env.dz[:,5]*a[:,1,3]*u[:,0]
    dU[:,2,7]+=.325*env.dz[:,6]*np.sum(qa[:,2]*a[:,2],1)*u[:,2]
    # In the external environment the same feedback need not be optimal.
    da=action_sensitivity(env,U,a,tangent,qa)
    B,qb=matrix(truth,a)
    dW=B@W
    gradient=(qb-truth.mu)*w[:,:,None]+np.einsum('nijk,nj->nik',truth.jump,w)
    dW[:,:,1:]+=np.einsum('nik,nikp->nip',gradient,da)
    return np.stack((dU,dW),axis=1)


def summarize(env,truth,state):
    U,W=state[:,0],state[:,1]
    z=np.einsum('ni,nij->nj',env.p,U)
    b=np.einsum('ni,nij->nj',truth.p,W)
    candidate=env.x-np.log(z[:,0])
    external=truth.x-np.log(b[:,0])
    g=-z[:,1:]/z[:,:1]
    g[:,:2]-=1.5*env.dz[:,:2]*env.p[:,:2]*(U[:,:2,0]/z[:,:1]-1)
    g[:,2]+=.15*env.dz[:,2]
    return candidate,g,external,-b[:,1:]/b[:,:1]


def integrate(theta,obs,truth,steps=32,raw=False):
    env=encode(theta,obs)
    y=initial(env,truth)
    h=1./steps
    for _ in range(steps):
        k1=rhs(env,truth,y)
        k2=rhs(env,truth,y+h*k1/2)
        k3=rhs(env,truth,y+h*k2/2)
        k4=rhs(env,truth,y+h*k3)
        y=y+(h/6)*(k1+2*k2+2*k3+k4)
    if raw:
        return y
    return summarize(env,truth,y)
