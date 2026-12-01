"""Joint distance/drift convex likelihood for exact and right-censored boundary times."""
import argparse
import gzip
import hashlib
import json
import sys
import time
from pathlib import Path
import numpy as np
import torch
from scipy.optimize import minimize
from scipy.special import log_ndtr,logsumexp

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from finite_link import CELL

LOG2PI=np.log(2*np.pi)


def logsurv(t,u,w):
    st=np.sqrt(t)
    a=(u+w*t)/st
    b=(-u+w*t)/st
    q=log_ndtr(a)
    h=-2*u*w+log_ndtr(b)
    return q+np.log(-np.expm1(h-q)), h, a


def parts(t,hit,u,w):
    f=np.empty_like(u)
    du,dw=np.empty_like(u),np.empty_like(u)
    ii=hit.astype(bool)
    v=t[ii]
    g=u[ii]+w[ii]*v
    f[ii]=.5*(LOG2PI+3*np.log(v)+g*g/v)-np.log(u[ii])
    du[ii]=g/v-1/u[ii]
    dw[ii]=g
    v=t[~ii]
    z,h,a=logsurv(v,u[~ii],w[~ii])
    H=np.exp(h-z)
    f[~ii]=-z
    du[~ii]=-2*np.exp(-.5*(a*a+LOG2PI)-z)/np.sqrt(v)-2*w[~ii]*H
    dw[~ii]=-2*u[~ii]*H
    return f,du,dw


def objective(x,t,hit,weights,theta,anchor,lamb):
    width=x.shape[1]
    u,w=x@theta[:width],x@theta[width:]
    f,du,dw=parts(t,hit,u,w)
    dev=theta-anchor
    return float(weights@f+.5*lamb*(dev@dev)), np.r_[x.T@(weights*du),x.T@(weights*dw)]+lamb*dev


def grad_function(x,t,hit,weights,anchor,lamb):
    d=x.shape[1]
    x,t,weights,anchor=[torch.tensor(v,dtype=torch.float64) for v in (x,t,weights,anchor)]
    mask=torch.tensor(hit.astype(bool))
    def fn(raw):
        param=torch.tensor(raw,dtype=torch.float64,requires_grad=True)
        u,w=x@param[:d],x@param[d:]
        v=t[mask]
        loss=(.5*(LOG2PI+3*torch.log(v)+(u[mask]+w[mask]*v).square()/v)-torch.log(u[mask]))@weights[mask]
        v=t[~mask]
        a=(u[~mask]+w[~mask]*v)/torch.sqrt(v)
        b=(-u[~mask]+w[~mask]*v)/torch.sqrt(v)
        q=torch.special.log_ndtr(a)
        h=-2*u[~mask]*w[~mask]+torch.special.log_ndtr(b)
        loss=loss-(q+torch.log(-torch.expm1(h-q)))@weights[~mask]+.5*lamb*(param-anchor).square().sum()
        grad,=torch.autograd.grad(loss,param)
        return loss.item(),grad.detach().numpy()
    return fn


def solve(x,t,hit,weights,mode="analytic",lamb=.0001):
    start=time.perf_counter()
    d=x.shape[1]
    anchor=np.r_[np.ones(d),np.zeros(d)]
    bounds=[(.05,9.)]*d+[(-10.,10.)]*d
    if mode=="analytic":
        fun=lambda p:objective(x,t,hit,weights,p,anchor,lamb)
    else:
        fun=grad_function(x,t,hit,weights,anchor,lamb)
    opt=minimize(fun,anchor,jac=True,method="L-BFGS-B",bounds=bounds,
                 options=dict(ftol=2e-14,gtol=5e-9,maxiter=1400))
    elapsed=time.perf_counter()-start
    lo,hi=np.array(bounds).T
    mapping=opt.x-np.clip(opt.x-opt.jac,lo,hi)
    if not np.all(np.isfinite(opt.x)) or np.max(abs(mapping))>1e-5:
        raise ArithmeticError((opt.message,max(abs(mapping))))
    return opt.x,dict(seconds=elapsed,iterations=opt.nit,objective=opt.fun,
                      projected_grad=float(np.max(abs(mapping))),success=bool(opt.success),
                      at_bounds=int(np.sum((abs(opt.x-lo)<1e-7)|(abs(opt.x-hi)<1e-7))))


def simplex(z):
    v=np.column_stack([np.zeros(len(z)),z,-z])
    return np.exp(v-logsumexp(v,axis=1)[:,None])


def synthetic():
    rows=[]
    for n in (1024,8192):
        for seed in (21,47,83,193):
            rng=np.random.default_rng(seed)
            x=simplex(rng.normal(size=(n,3)))
            xv=simplex(rng.normal(size=(3000,3)))
            aw=np.array([1.3,.8,1.4,.5,.9,1.6,1.1,.3,-1.4,-.7,.6,1.0,-.3,-1.2])
            d=x.shape[1]
            u,w=x@aw[:d],x@aw[d:]
            t=rng.wald(u/abs(w),u**2)
            t[(w>0)&(rng.random(n)>np.exp(-2*u*w))]=np.inf
            censor=rng.uniform(.6,2.0,n)
            hit=(t<=censor)
            t=np.minimum(t,censor)
            weights=np.full(n,1/n)
            fits={}
            for mode in (("analytic","autograd") if seed in (21,83) else ("autograd","analytic")):
                z,r=solve(x,t,hit,weights,mode)
                uv=xv@z[:d];wv=xv@z[d:]
                prob=-np.expm1(logsurv(1.,uv,wv)[0])
                true=-np.expm1(logsurv(1.,xv@aw[:d],xv@aw[d:])[0])
                fits[mode]=r|dict(weights=z.tolist(),held_probability_mae=float(abs(prob-true).mean()))
            delta=np.max(abs(np.array(fits["analytic"]["weights"])-fits["autograd"]["weights"]))
            assert abs(fits["analytic"]["objective"]-fits["autograd"]["objective"])<1e-9 and delta<1e-3
            rows.append(dict(n=n,seed=seed,distinct=len(np.unique(x,axis=0)),hits=int(hit.sum()),fits=fits,weight_gap=delta))
    return rows


def checks():
    rng=np.random.default_rng(25021)
    m=80;t=rng.uniform(.2,1.5,m);u=rng.uniform(.3,2.,m);w=rng.uniform(-1.4,1.4,m); hit=rng.random(m)<.5
    h=1e-5
    f,du,dw=parts(t,hit,u,w)
    gu=(parts(t,hit,u+h,w)[0]-parts(t,hit,u-h,w)[0])/(2*h)
    gw=(parts(t,hit,u,w+h)[0]-parts(t,hit,u,w-h)[0])/(2*h)
    min_eig=1e9
    for j in range(m):
        d1=(parts(t,hit,u+h,w)[1:][0][j]-parts(t,hit,u-h,w)[1:][0][j])/(2*h)
        d2=(parts(t,hit,u,w+h)[2][j]-parts(t,hit,u,w-h)[2][j])/(2*h)
        off=(parts(t,hit,u+h,w)[2][j]-parts(t,hit,u-h,w)[2][j])/(2*h)
        min_eig=min(min_eig,float(np.linalg.eigvalsh([[d1,off],[off,d2]])[0]))
    err=float(max(abs(gu-du).max(),abs(gw-dw).max()))
    assert err<1e-7 and min_eig>-1e-8
    return dict(jacobian_max=err,numerical_hessian_min=min_eig)


def hazard_fit(x,t,hit,weights):
    cuts=np.arange(5)/4
    expose=np.minimum(np.maximum(t[:,None]-cuts[:-1],0.),.25)
    interval=np.minimum(3,np.ceil(t*4).astype(int)-1)
    event=np.eye(4)[interval]*hit[:,None]
    d=x.shape[1]
    def obj(v):
        b=v.reshape(d,4)
        z=x@b
        H=expose*np.exp(z)
        return float(weights@(H-event*z).sum(1)+.00005*(v@v)),(x.T@(weights[:,None]*(H-event))).ravel()+.0001*v
    opt=minimize(obj,np.zeros(d*4),jac=True,method="L-BFGS-B",bounds=[(-15.,8.)]*(4*d),
                 options=dict(ftol=1e-14,gtol=1e-8,maxiter=1100))
    assert opt.success
    return opt.x.reshape(d,4)


def score_rows(nll,prob,hit,ids):
    return [{"donor":str(s),"n":int((ids==s).sum()),"nll":float(nll[ids==s].mean()),
        "brier":float(np.square(prob[ids==s]-hit[ids==s]).mean()),"expected":float(prob[ids==s].sum()),
        "events":int(hit[ids==s].sum())} for s in np.unique(ids)]


def allen(root):
    paths=[root/"coherent-path"/(v+"-paths.json.gz") for v in ("train","prospective16","reserve8")]
    paths.append(root/"new-allen-panel"/"landmarks.json.gz")
    data=[];ident=[]
    for p in paths:
        d=json.load(gzip.open(p))
        data.append(np.concatenate([np.array(d[k]["rows"]) for k in sorted(d)]))
        ident.append(np.concatenate([[k]*len(d[k]["rows"]) for k in sorted(d)]))
    assert len(set(np.concatenate(ident)))==sum(len(set(v)) for v in ident)
    arrays=[np.concatenate(data[:2]),np.concatenate(data[2:])]
    ids=[np.concatenate(ident[:2]),np.concatenate(ident[2:])]
    results={}
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    for kind in ("constant","plain","native"):
        raw=[]
        for v in arrays:
            gap=v[:,0]
            if kind=="native":
                uv,inv=np.unique(gap/2,return_inverse=True)
                eq=np.array([CELL.equity(a)/CELL.boundary for a in uv])[inv]
                loss=np.array([(CELL.amortized+CELL.terminal-CELL.bond(a))/CELL.boundary for a in uv])[inv]
            else:
                eq,loss=gap,gap**2
            raw.append(np.column_stack([eq,loss,v[:,1],v[:,2],v[:,7],v[:,8]]))
        m,sz=raw[0].mean(0),np.maximum(raw[0].std(0),1e-6)
        x,xv=([np.ones((len(z),1)) for z in raw] if kind=="constant"
              else [simplex(np.clip((z-m)/sz,-4,4)) for z in raw])
        (t,hit),(tv,hitv)=[(d[:,3]/20.,d[:,4].astype(bool)) for d in arrays]
        s,counts=np.unique(ids[0],return_counts=True)
        rate=dict(zip(s,counts))
        wt=np.array([1/len(s)/rate[k] for k in ids[0]])
        theta,stats=solve(x,t,hit,wt,lamb=.0001)
        d=x.shape[1]; u,w=xv@theta[:d],xv@theta[d:]
        nll=parts(tv,hitv,u,w)[0]+hitv*np.log(20.)
        probs=-np.expm1(logsurv(1.,u,w)[0])
        bp=hazard_fit(x,t,hit,wt)
        z=xv@bp
        expo=np.clip(tv[:,None]-np.arange(4)/4,0,.25)
        bin_idx=np.minimum(3,np.ceil(tv*4).astype(int)-1)
        h_nll=np.sum(expo*np.exp(z),axis=1)-hitv*z[np.arange(len(z)),bin_idx]+hitv*np.log(20.)
        hp=-np.expm1(-.25*np.exp(z).sum(1))
        results[kind]=dict(first_passage=score_rows(nll,probs,hitv,ids[1]),constant_hazard_bins=score_rows(h_nll,hp,hitv,ids[1]),
             train_unique=int(len(np.unique(x,axis=0))),weights=theta.tolist(),hazard_weights=bp.tolist(),stats=stats)
    return dict(hashes=hashes,rows=[len(z) for z in arrays],cohorts=[sorted(set(v)) for v in ident],results=results)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    args=p.parse_args()
    torch.set_num_threads(1)
    out={"validation":checks(),"synthetic":synthetic(),"allen":allen(args.root)}
    print(json.dumps(out,indent=2,allow_nan=False))
