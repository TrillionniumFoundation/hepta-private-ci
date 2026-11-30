"""Identifiable terminal-only, direct two-layer first-passage learning and matched BP."""
from pathlib import Path
import argparse
import itertools
import json
from time import perf_counter
import numpy as np
from scipy.optimize import lsq_linear,minimize,linear_sum_assignment
from scipy.special import ndtr,ndtri,roots_hermitenorm
DIM,K,OFFSET=4,3,.5
S=np.sqrt(2/np.pi)
TEACHER=np.array([[1.,.15,.20,-.10],[.25,.90,-.12,.24],[-.16,.1,.90,.28]])
TEACHER/=np.linalg.norm(TEACHER,axis=1,keepdims=True)
MIX=np.array([.55,.8,.48])
BIAS=.45
PROBES=np.array([[1.,.2,-.4,.7],[-.4,.3,.6,-.2],[.2,-.9,.1,.4],[.9,-.4,-.6,.1]])
PROBES/=np.linalg.norm(PROBES,axis=1,keepdims=True)
def hidden(x,w):
    a=np.exp(np.clip(OFFSET+x@w.T,-100,100))
    return 2*ndtr(-a),-S*a*np.exp(-a*a/2)
def prob(x,w,v,c):
    a,_=hidden(x,w);return 2*ndtr(-(a@v+c))
def direction_moments(x,u,weights):
    responses=(u-np.sum(u*weights))*weights
    first=responses@x;second=x.T@(responses[:,None]*x)-np.eye(DIM)*sum(responses)
    val,vec=np.linalg.eigh(second)
    # Pick the K largest algebraic eigenvalues, since E[h''] is positive here.
    ix=np.argsort(val)[-K:];eig=val[ix]
    if eig.min()<=1e-12:raise ArithmeticError('non-positive estimated component')
    basis=vec[:,ix];whiten=basis/np.sqrt(eig);candidates=[]
    for e in PROBES:
        z=x@e;rr=responses*z
        third=x.T@(rr[:,None]*x)-rr.sum()*np.eye(DIM)-np.outer(first,e)-np.outer(e,first)
        ev,q=np.linalg.eigh(whiten.T@third@whiten)
        raw=(basis*np.sqrt(eig))@q
        raw/=np.linalg.norm(raw,axis=0)
        coeff=np.linalg.lstsq(raw,first,rcond=None)[0]
        directions=(raw*np.sign(-coeff)).T
        candidates.append((float(np.min(np.diff(ev))),directions))
    gap,w=max(candidates,key=lambda pair:pair[0])
    return w,gap,eig.tolist()
def direct(x,p,weights):
    u=-ndtri(p/2)
    w,gap,eigen=direction_moments(x,u,weights)
    h,_=hidden(x,w);design=np.column_stack((h,np.ones(len(x))))
    response=lsq_linear(design*np.sqrt(weights)[:,None],u*np.sqrt(weights),bounds=(1e-6,np.inf))
    v=response.x[:-1];c=response.x[-1]
    return w,v,c,dict(gap=gap,second_eigenvalues=eigen)
def fit_bp(x,target,seed):
    rg=np.random.default_rng(58629+seed)
    init=np.r_[rg.normal(size=(K,DIM)).ravel(),np.full(K,.5),.5]
    def unpack(v):
        vv=v[:K*DIM].reshape(K,DIM);scale=np.linalg.norm(vv,axis=1,keepdims=True).clip(1e-10)
        return vv/scale,scale,v[K*DIM:-1],v[-1]
    def obj(v):
        w,scale,mixing,b=unpack(v)
        h,hp=hidden(x,w);u=h@mixing+b;p=(2*ndtr(-u)).clip(1e-13,1-1e-13)
        loss=-np.mean(target*np.log(p)+(1-target)*np.log1p(-p))
        resid=(p-target)/(p*(1-p))*(-S*np.exp(-u*u/2))/len(x)
        g=((resid[:,None]*hp)*mixing).T@x
        g=(g-(g*w).sum(axis=1,keepdims=True)*w)/scale
        return loss,np.r_[g.ravel(),resid@h,resid.sum()]
    result=minimize(obj,init,jac=True,method='L-BFGS-B',bounds=[(None,None)]*(K*DIM)+[(1e-6,5.)]*(K+1),
                    options={'maxiter':180,'gtol':1e-9,'ftol':1e-13,'maxls':40})
    w,_,v,c=unpack(result.x)
    return w,v,c,dict(iterations=result.nit,success=bool(result.success),message=result.message,
                       raw_gradient=float(abs(result.jac).max()))
def metrics(x,w,v,c):
    a=TEACHER@w.T
    ii,jj=linear_sum_assignment(-a)
    return dict(rmse=float(np.sqrt(np.mean((prob(x,TEACHER,MIX,BIAS)-prob(x,w,v,c))**2))),
         max_angle_degree=float(np.rad2deg(np.arccos(np.clip(a[ii,jj],-1,1))).max()),
         bias=float(c),mix=v.tolist(),directions=w.tolist())
def quadrature(out):
    results=[]
    for order in (12,20,32):
        nodes,q=roots_hermitenorm(order);q/=np.sqrt(2*np.pi)
        grids=np.meshgrid(*([nodes]*DIM),indexing='ij');x=np.stack([g.ravel() for g in grids],axis=1)
        weights=np.prod(np.array(np.meshgrid(*([q]*DIM),indexing='ij')),axis=0).ravel()
        p=prob(x,TEACHER,MIX,BIAS)
        w,v,c,extra=direct(x,p,weights)
        evaluation=metrics(np.random.default_rng(185).normal(size=(3000,DIM)),w,v,c)
        results.append(dict(order=order,**evaluation,**extra))
    nodes,q=roots_hermitenorm(128);q/=np.sqrt(2*np.pi)
    h=2*ndtr(-np.exp(OFFSET+nodes))
    coeff=[float(q@(h*t)) for t in (nodes,nodes**2-1,nodes**3-3*nodes)]
    (out/'quadrature.json').write_text(json.dumps(dict(hermite_coeff=coeff,results=results),indent=2)+'\n')
def run(out,seed):
    rows=[];held=np.random.default_rng(76000+seed).normal(size=(6000,DIM))
    for n in (2048,32768):
        rng=np.random.default_rng(seed+1000*n);x=rng.normal(size=(n,DIM));p=prob(x,TEACHER,MIX,BIAS)
        for shots in (1,16,256,0):
            if shots:
                count=rng.binomial(shots,p);target=count/shots;direct_target=(count+.5)/(shots+1)
            else:target=direct_target=p
            for alg in ('direct','bp'):
                t=perf_counter()
                try:
                    if alg=='direct':w,v,c,info=direct(x,direct_target,np.full(n,1/n))
                    else:w,v,c,info=fit_bp(x,target,seed)
                except ArithmeticError as err:
                    rows.append(dict(n=n,shots=shots,solver=alg,error=str(err)));continue
                sec=perf_counter()-t
                rows.append(dict(n=n,shots=shots,solver=alg,seconds=sec,**metrics(held,w,v,c),**info))
                print(seed,n,shots,alg,round(rows[-1]['rmse'],5),flush=True)
            (out/f'seed-{seed}.json').write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('mode');ap.add_argument('output',type=Path);a=ap.parse_args()
    if a.mode=='quadrature':quadrature(a.output)
    else:run(a.output,int(a.mode))
