"""Recover mixed supergradients at max-loss kinks without changing the incumbent."""
import numpy as np
from scipy.optimize import linprog
from fluid import (require,der,linbound,Path,torch,Law,Book,Portfolio,BASE,WIDTH,
                   utility,read,check_sources,initialize,dump,digest,time)
from fluid_separate import Combined, PAD, LABELS
from fluid_curve import bounds,factor,propagate


def max_weights(p,e,de,adj,x,window):
    # A small LP. Its output only proposes nonnegative weights. Re-evaluate the bound from scratch.
    head=e.argmax(-1)
    n,t=e.shape[:2]
    j,k=np.indices((n,t))
    h=e[j,k,head]
    indices=np.nonzero((h[...,None]-e<=window)&(np.arange(4)!=head[...,None]))
    a,b,c=indices
    r=len(a)
    w0=np.eye(4)[head]
    if not r:
        return w0,0
    grad=(de/p.book.scale)[...,None]*p.jac
    first=grad[j,k,head]
    g0=-np.sum(adj[...,None]*(grad.sum(2)/8.+.5*first),axis=1)
    g=np.bincount(p.map.ravel(),g0.ravel(),minlength=p.n)
    change=-.5*adj[a,b,None]*(grad[indices]-first[a,b])
    diff=np.zeros((p.n,r))
    diff[p.map[a],np.arange(r)[:,None]]=change
    penalty=.5*adj[a,b]*(h[a,b]-e[indices])
    ids,ordinals=np.unique(a*4+b,return_inverse=True)
    constraints=np.zeros((len(ids),r))
    constraints[ordinals,np.arange(r)]=1.
    scale=max(1.e-10,float(abs(g).max()))
    block=np.concatenate((diff/scale,-p.A.T,-np.eye(p.n)),axis=1)
    cap=np.pad(constraints,((0,0),(0,p.n+len(p.b))))
    obj=np.r_[(penalty-x@diff)/scale,p.b,np.ones(p.n)]
    fit=linprog(obj,A_ub=np.vstack((block,cap)),b_ub=np.r_[-g/scale,np.ones(len(ids))],
                bounds=(0.,None),method="highs",options={"primal_feasibility_tolerance":1.e-9,
                                                          "dual_feasibility_tolerance":1.e-9})
    require(fit.success,"max weights")
    w=np.zeros_like(w0)
    w[indices]=np.clip(fit.x[:r],0.,1.)
    w[j,k,head]=np.maximum(0.,1.-w.sum(-1))
    w/=w.sum(-1,keepdims=True)
    return w,r


def adjusted(obj,x,w,e,y,gap):
    p=obj.p
    low,high,pmin=bounds(p)
    v,vals=obj.reduce(y)
    a=.125+.5*w
    D=a[:,:,0]*(2.+np.maximum(0.,-p.book.scale[0]*e[:,:,0]-np.log(pmin)))/p.book.scale[0]
    D+=(a[:,:,1:]*(np.sqrt(high[:,:,1:])+np.sqrt(e[:,:,1:]))**2).sum(-1)
    D+=.5*np.maximum(0.,high.max(-1)-(w*low).sum(-1))
    b=obj.beta_row
    fmax=np.maximum(factor(p.low,b),factor(p.high,b))
    grad=der(y,b)
    theta=.001
    radius=grad*(b*WIDTH**2/(2.*fmax**3)+(1.-theta)/(D*der(p.low,b)**2))
    error=grad*(gap+(1./theta-1.)*gap**2/D)
    bill,stages=propagate(obj,vals,radius,error,0.)
    return v,bill,min(z["minimum"] for z in stages)


def support(p,x,window,coeffs=(.5,.5)):
    obj=Combined(p)
    z=p.c+np.einsum("ntmk,nk->ntm",p.jac,x[p.map])
    cost=z*z
    cost[:,:,0]=-np.log(z[:,:,0])
    e=cost/p.book.scale
    y=1.-e.sum(-1)/8.-e.max(-1)/2.-p.fee
    de=2*z
    de[:,:,0]=-1./z[:,:,0]
    require(min(coeffs)>=0. and sum(coeffs)==1.,"mixture")
    M=sum(a*h.backward(h.reduce(y)[1])[0]*der(y,h.beta_row) for a,h in zip(coeffs,obj.criteria))
    w,count=max_weights(p,e,de,M,x,window)
    require(w.min()>=0. and abs(w.sum(-1)-1.).max()<1.e-14,"convex weights")
    gap=.5*np.maximum(0.,e.max(-1)-(w*e).sum(-1))
    v=slack=0.
    for a,h in zip(coeffs,obj.criteria):
        f,b,_=adjusted(h,x,w,e,y,gap)
        v+=a*f
        slack+=a*b
    coeff=-(.125+.5*w)*M[...,None]*de/p.book.scale
    loc=np.einsum("ntm,ntmk->nk",coeff,p.jac)
    g=np.bincount(p.map.ravel(),loc.ravel(),minlength=p.n)
    d,res,dual=linbound(g,x,p.A,p.b)
    return dict(window=window,value=v,upper=v+slack+d+PAD,pad=PAD,charge=slack,linear=d,
                max_defect=float(gap.max()),dual=dual.tolist(),dual_residual=res,candidates=count,
                mixed=int((w.max(-1)<1.-1.e-10).sum()))


@torch.no_grad()
def run():
    clock=time.monotonic()
    out=Path("fluid-dual.json")
    require(not out.exists(),"fresh")
    net,panel,_=initialize(False)
    book=Book(net,panel,Law(panel.tree))
    lock=read("fluid-separation.json")
    check_sources(lock)
    rows=[]
    for i,row in enumerate(lock["reports"]):
        p=Portfolio(book,i)
        x=np.asarray(row["x"])
        opts=[support(p,x,r) for r in (1.e-7,1.e-5,1.e-4)]
        best=min(opts,key=lambda v:v["upper"])
        require(all(abs(v["value"]-row["proof"]["value"])<2.e-12 and v["upper"]>=row["checked"]
                    for v in opts),"mixed and endpoint")
        upper=min(best["upper"],row["proof"]["upper"])
        gain=row["lower"]-upper
        rows.append(dict(proof=best,upper=upper,separation=gain,conservative_ce=2.*max(0.,gain)/(1.+BASE),
                         resolved=gain>0.,alternatives=[v["upper"] for v in opts]))
        print(i,gain,best["linear"],best["charge"],best["mixed"],flush=True)
    names=("fluid-dual.json","fluid_dual.py","fluid_separate.py","fluid_curve.py","fluid.py",
           "fluid-separation.json","fluid-training.json")
    dump(out,dict(reports=rows,sources={k:digest(k) for k in names[1:]},seconds=time.monotonic()-clock))


if __name__=="__main__":
    run()
