"""Finite-step robust feedback. Upper bound the global fixed-envelope objective by cuts."""
import time
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from mixture import (Mix,VARIANTS,heads,floor,training_groups,DESIGN,initialize,
                     torch,Book,Law,BASE,utility,payoff,der,Pairs,DEN,codebook,read,require,check_sources,dump,digest)


class Level(Mix):
    def __init__(self,p,g):
        super().__init__(p,g)
        low,high=self.interval(p.low-1.e-10),self.interval(p.high+1.e-10)
        self.extreme=[[a[0],b[1]] for a,b in zip(low,high,strict=True)]
        self.global_slopes=self.links(self.extreme)
        self.scale=1.e5

    def bounds(self,y,e):
        f=self.average((utility(y,BASE)-utility(self.y,BASE)).mean(1))
        h=np.stack([self.average(x) for x in ((self.e-e).mean(1)/8.).T],1)
        d=utility(y,self.brow)-utility(self.y,self.brow)
        m,adj=self.cone(d,self.global_slopes)
        return f,m,h,adj

    def supports(self,x,k):
        p=self.p
        state=p.state(p.real(x))
        err=state**2
        require(state[:,:,0].min()>0.,"text mass")
        err[:,:,0]=-np.log(state[:,:,0])
        e=err/p.book.scale
        y=payoff(e,p.fee)
        require(np.min(y-p.low)>-1.e-10 and np.max(y-p.high)<1.e-10,"enclosure")
        f,m,h,adj=self.bounds(y,e)
        derivative=-2.*state
        derivative[:,:,0]=1./state[:,:,0]
        de=derivative[...,None]*p.jac/p.book.scale[:,None]
        active=(e==e.max(-1,keepdims=True)).astype(float)
        active/=active.sum(-1,keepdims=True)
        dy=np.einsum("ntm,ntmk->ntk",.125+.5*active,de)
        gf=self.combine((dy*der(y,BASE)[...,None]).mean(1))
        gm=self.combine(np.einsum("nt,ntk->nk",adj*der(y,self.brow),dy))
        g=[gf,gm]
        v=[f,m]
        if k!="utility":
            gh=np.stack([self.combine(s.mean(1)/8.) for s in de.transpose(2,0,1,3)],1)
            g.append(heads(gh,k).reshape(-1,p.n))
            v.append(heads(h,k).ravel())
        a=np.vstack(g)
        value=np.concatenate(v)
        require(abs(floor(f,m,h,k)-min(value))<1.e-14,"order")
        return value,a,value-a@x

    def integer(self,z,k):
        p=self.p
        j,cap=p.settle(z/DEN)
        require(np.array_equal(j,z),"integer control")
        y,e=self.score(cap)
        f,m,h,_=self.bounds(y,e)
        fixed=floor(f,m,h,k)
        val=self.certify(y,e)
        post=floor(*val,k)
        require(fixed<=post+2.e-12,"nested guarantee")
        units=p.amount
        lots=(z*units)//DEN
        # Use realized exposures, not nominal fractions, to apply continuous cuts.
        real=np.divide(lots,units,out=np.zeros(p.n),where=units>0)
        require(np.max(abs(p.real(real)-cap))<2.e-8,"integer subset")
        return fixed,post

    def master(self,g,q):
        p=self.p
        fac=self.scale
        a=np.zeros((len(g)+len(p.b),p.n+1))
        a[:len(g),:-1]=-g*fac
        a[:len(g),-1]=1.
        a[len(g):,:-1]=p.A
        fit=linprog(np.r_[np.zeros(p.n),-1.],A_ub=a,b_ub=np.r_[q*fac,p.b],
                    bounds=[(0.,1.)]*p.n+[(None,None)],method="highs",
                    options=dict(dual_feasibility_tolerance=1.e-9,primal_feasibility_tolerance=1.e-9))
        if not fit.success:
            return int(fit.status),None
        dual=np.maximum(-fit.ineqlin.marginals,0.)
        total=dual[:len(g)].sum()
        require(total>0.,"dual")
        w=dual[:len(g)]/total
        mu=dual[len(g):]/(fac*total)
        ub=float(q@w+p.b@mu+np.maximum(w@g-p.A.T@mu,0.).sum())
        return 0,(p.feasible(fit.x[:-1]),ub,fit.x[-1]/fac,w,mu)


def maximize(m,k,old,limit=96):
    p=m.p
    x=np.ones(p.n)
    words=np.asarray(old["settled"])
    init,prior=m.integer(words,k)
    require(abs(prior-old["minimum"])<2.e-12,"earlier guarantee")
    lower=max(0.,init)
    witness=words if init>0. else np.full(p.n,DEN)
    smooth=None
    averaged=False
    best=prior
    winner=-1
    winner_fixed=init
    x_lower=0.
    upper=float("inf")
    status=0
    count=0
    q=g=None
    weight=None
    for j in range(limit):
        v,grad,intercept=m.supports(x,k)
        x_lower=max(x_lower,float(v.min()))
        if g is None:
            g,q=grad,intercept
            count=len(g)
        else:
            # Retain every active dual plane plus the initial planes. Add a
            # limited number of the currently tightest constraints at each step.
            index=np.argsort(v,kind="stable")[:12]
            keep=(weight>1.e-13)
            keep[:len(v)]=True
            keep[-24:]=True
            g=np.vstack((g[keep],grad[index]))
            q=np.r_[q[keep],intercept[index]]
            count+=len(index)
        status,result=m.master(g,q)
        if status:
            break
        candidate,ub,target,weight,mu=result
        require(abs(ub-target)<1.e-8,"master pricing")
        upper=min(upper,ub)
        # A feasible policy at the maximum of the cutting-plane model.
        smooth=candidate if smooth is None else .75*smooth+.25*candidate
        for joint in ([False,True] if j>0 else [False]):
            z,_=p.settle(smooth if joint else candidate)
            actual,post=m.integer(z,k)
            if actual>lower:
                lower,witness=actual,z
            if post>max(1.e-10,best+1.e-14):
                words,best,winner,winner_fixed=z,post,j,actual
                averaged=joint
        require(upper>=max(lower,x_lower)-1.e-9,"weak duality")
        if upper-lower<=max(5.e-9,.02*upper):
            break
        x=candidate
    return dict(prior=prior,initial=init,upper=upper if np.isfinite(upper) else None,
                lower=lower,continuous=x_lower,fixed=winner_fixed,minimum=best,settled=words.tolist(),
                witness=witness.tolist(),averaged=averaged,improved=bool(winner>=0),which=winner,calls=j+1,planes=count,status=status,
                resolved=bool(np.isfinite(upper) and upper-lower<=max(5.e-9,.02*upper)))


@torch.no_grad()
def train():
    dest=Path("level-training.json")
    require(not dest.exists(),"new")
    start=time.monotonic()
    old=read("mixture-training.json")
    check_sources(old)
    g=training_groups()
    net,panel,_=initialize(False)
    require(codebook(panel)==old["codes"],"same signals")
    book=Book(net,panel,Law(panel.tree))
    reports=[]
    for i,row in enumerate(old["reports"]):
        m=Level(Pairs(book,i),g)
        outcomes={}
        for k in VARIANTS:
            v=maximize(m,k,row[k])
            outcomes[k]=v
            print(i,k,v["calls"],v["upper"],v["lower"],v["minimum"],time.monotonic()-start,flush=True)
        reports.append(outcomes)
    names=("MIXTURE_LEVEL.md","mixture_level.py","mixture.py","mixture-training.json","two_pair.py",
           "fluid.py","tree_policy.py","tree_risk.py","tree_exit.py","MIXTURE.md")
    dump(dest,dict(reports=reports,codes=old["codes"],dates=old["dates"],denominator=DEN,groups=20,
                   sources={k:digest(k) for k in names},seconds=time.monotonic()-start))


if __name__=="__main__":
    train()
