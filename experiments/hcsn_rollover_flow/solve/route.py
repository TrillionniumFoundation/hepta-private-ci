"""Task-driven trajectory amplitudes on two layers, with an exactly eliminated head."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
from flow.paired import load, risk
from flow.kernel import flow, DT
from scipy.linalg import cho_solve, cho_factor, solve_triangular
from scipy.spatial.distance import cdist
from scipy.optimize import minimize
from pathlib import Path
import numpy as np
import csv, time, hashlib

HERE=Path(__file__).resolve().parent
CLOCK=time.perf_counter
PENS=(.01,.1,1.,10.)
MODES=('hx','poly','leak','bypass','no_call','no_risk','fir')
RANK=64


def target(x,mode,amp,rho):
    """Two-tap linear drive; rho cancels part of the zero-state linear response."""
    if mode=='bypass':
        return amp*x
    z=x.copy()
    z[:,1:]-=rho*x[:,:-1]
    if mode=='fir':
        return z*amp
    return flow(z*(amp/DT),mode,1.5)[0]


def derivative(x):
    return np.diff(x,axis=1,prepend=x[:,:1])


def descriptors(x,task,mode,cache=None):
    from adaptive.fit import features
    if task=='av':
        views=(x[:,:,:10],derivative(x[:,:,10:]))
    else:
        views=(x,derivative(x))
    for i,y in enumerate(views):
        scale=np.maximum(y.std((0,1)),1.e-5) if cache is None else cache[4*i][0]
        v=(y/scale).clip(-5.,5.)
        for amp in [.05,.35]:
            a=target(v,mode,amp,.65)
            for flat in (False,True):
                h=target(a/amp,mode,.15,.35 if flat else .85)
                if flat:
                    z=h.reshape(len(x),-1)
                elif task=='har':
                    z=features(h,'quadratic')[:,:-1]
                else:
                    z=np.c_[h.mean(1),h.std(1),np.diff(h,axis=1).std(1),h.max(1),h.min(1)]
                yield scale,z


def embed(z,cache):
    mu,std,nodes,l,offset=cache[1:]
    x=((z-mu)/std).clip(-5.,5.)/np.sqrt(z.shape[1])
    k=np.exp(-.5*cdist(x,nodes,'sqeuclidean'))
    return solve_triangular(l,k.T,lower=True).T-offset


def fit_dictionary(x,task,mode,seed):
    n=len(x)
    idx=np.random.default_rng(seed+933).permutation(n)
    rank=128 if task=='har' else 64
    state=[]
    bank=[]
    for j,(scale,z) in enumerate(descriptors(x,task,mode)):
        rows=np.roll(idx,rank*j)[:rank] if task=='har' else idx[:rank]
        mu=z.mean(0)
        std=np.maximum(z.std(0),1.e-5)
        nodes=((z[rows]-mu)/std).clip(-5.,5.)/np.sqrt(z.shape[1])
        kernel=np.exp(-.5*cdist(nodes,nodes,'sqeuclidean'))
        l=np.linalg.cholesky(kernel+1.e-6*np.eye(rank))
        item=[scale,mu,std,nodes,l,0.]
        a=embed(z,item)
        item[-1]=a.mean(0)
        bank.append(a-item[-1])
        state.append(item)
    return state,np.stack(bank,axis=1)


def transform(x,task,mode,state):
    return np.stack([embed(z,s)for s,(_,z)in zip(state,descriptors(x,task,mode,state))],1)


class Reduced:
    """phi(d) and its derivative, including exact boundary derivatives at d_j=0."""
    def __init__(self,f,y):
        n,self.m,self.rank=f.shape
        self.n=n
        self.z=f.reshape(n,-1)
        self.y=y-y.mean(0)
        self.mean=y.mean(0)
        self.g=self.z.T@self.z
        self.b=self.z.T@self.y
        self.yy=np.sum(self.y**2)
        self.calls=0
    def solution(self,d,lam):
        self.calls+=1
        q=np.sqrt(np.repeat(np.maximum(d,0.),self.rank))
        m=(self.g*q)*q[:,None]
        m.flat[::len(m)+1]+=lam
        w=cho_solve(cho_factor(m,overwrite_a=True,check_finite=False),self.b*q[:,None],check_finite=False)*q[:,None]
        res=(self.b-self.g@w).reshape(self.m,-1)
        return (self.yy-np.sum(w*self.b))/self.n,-np.sum(res**2,axis=1)/(lam*self.n),w

    def train(self,lam):
        d=np.ones(self.m)/self.m
        self.calls=0
        initial,g0,uniform=self.solution(d,lam)
        def fun(v):
            a,b,w=self.solution(v,lam)
            return (a,b)
        # Tight solver tolerance, derivative evaluated from the exact linear solve.
        r=minimize(fun,d,jac=True,method='SLSQP',bounds=[(0.,1.)]*self.m,
                   constraints=[dict(type='eq',fun=lambda a:a.sum()-1,jac=lambda a:np.ones_like(a))],
                   options=dict(ftol=1.e-12,maxiter=110))
        assert r.success, r
        d=np.maximum(r.x,0.);d/=d.sum()
        val,g,w=self.solution(d,lam)
        assert val<=initial+1.e-10
        assert d@g-g.min()<1.e-5
        return uniform,w,d,initial,val,float(d@g-g.min())


def predict(f,w,c):
    return f.reshape(len(f),-1)@w+c
