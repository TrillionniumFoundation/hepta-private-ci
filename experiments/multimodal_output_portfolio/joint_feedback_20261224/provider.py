"""Two causally matched offer streams. A purchase is a quantity, never a product of decision variables."""
from pathlib import Path
import time
import os
import json

import numpy as np
from scipy import sparse
from scipy.optimize import linprog
from tree_safe_eval import codes
from mixture import (Mix,training_groups,Book,Law,DESIGN,read,digest,dump,check_sources,codebook,initialize,
                     torch,DEN,BASE,der,payoff,Pairs,require,floor,utility)

INDEX=[j for j,a in enumerate(DESIGN) if a[2] in ("constant","recursive")]
NAMES=("parent","partner","half","single","constant","joint")


def peer(i):
    seed,arm,name=DESIGN[i]
    j=i^2
    require(i in INDEX and DESIGN[j][:2]==DESIGN[i][:2] and
            set((name,DESIGN[j][2]))=={"constant","recursive"},"symmetric match")
    return j


def stream(book):
    # n, delivery date, head, date bought. Color restrictions update all old lots.
    z=np.empty((book.law.n,4,4,4))
    z[:,:,0,:]=(63./64.)*book.tilt
    z[:,:,1:,:]=np.tri(4)[None,:,None,:]*book.delta[book.law.leaf].transpose(0,2,1)[:,None]
    return z


class Purchase:
    def __init__(self,book,i):
        book.select(peer(i))
        self.peer=stream(book)
        self.p=p=Pairs(book,i)
        self.book=book
        self.parent=stream(book)
        self.change=self.peer-self.parent
        self.h=p.l.tree.raw
        self.cut=np.r_[0,np.cumsum(p.l.tree.width)]
        self.nodes=int(self.cut[-1])
        c=np.stack([a+b for a,b in zip(self.cut[:4],self.h)],1)
        self.all=c
        self.at=c[p.l.tree.first]
        self.modes=4*c[...,None]+np.arange(4)
        self.leaf=p.l.leaf
        self.on=book.on[i]
        self.org=p.old
        self.baseline=p.state(self.org)
        self.schedule()

    def collapse(self,a):
        q=np.empty((self.nodes,4),dtype=a.dtype)
        q[self.at]=a
        require(np.array_equal(q[self.at],a),"predictable amounts")
        return q

    def schedule(self):
        p=self.p
        # The partner's per-head lot fractions z satisfy 0 <= z <= b + Hx.
        c=self.collapse(self.org)/self.book.ord
        rows=np.empty((self.nodes,),dtype=int)
        index=np.empty_like(rows)
        for t in range(4):
            nodes,pos=np.unique(self.at[:,t],return_index=True)
            index[nodes]=pos
            rows[nodes]=t
        j,t,m=np.indices((self.nodes,1,4)).reshape(3,-1)
        t=rows[j]
        r=index[j]
        rr=4*j+m
        data=[]
        for dt,sign in ((0,1),(-1,-1)):
            cond=((t+dt)>=0)&((t+dt)<3)
            ww=t[cond]+dt
            col=p.where[r[cond],ww,m[cond]]
            coeff=sign*p.d[r[cond],ww,m[cond]]/self.book.ord[m[cond]]
            data.append((coeff,rr[cond],col))
        v,a,b=(np.concatenate(x) for x in zip(*data))
        self.H=sparse.csr_matrix((v,(a,b)),shape=(4*self.nodes,p.n))
        self.offset=c.ravel()
        self.scheduled=self.collapse(self.on)/self.book.ord
        require(np.allclose((self.offset+self.H@np.ones(p.n)).reshape(-1,4),self.scheduled,
                            rtol=0,atol=1.e-13),"end schedule")

    def box(self):
        # First minimize (maximize) separately over provider at every lot.
        # Each scalar state lies on a single head, hence only one pair per date.
        p=self.p
        centers=[]
        for choose in (np.minimum,np.maximum):
            kernel=choose(self.peer,self.parent)
            base=np.concatenate((self.book.base[:,:,None],
                           np.broadcast_to((self.book.init-self.book.y)[:,None],kernel.shape[:3][:2]+(3,))),2)
            lots=(p.old/self.book.ord)[self.leaf].transpose(0,2,1)
            center=base+(lots[:,None]*kernel).sum(-1)
            delta=(p.d[:,:3]/self.book.ord)[self.leaf].transpose(0,2,1)
            diff=delta[:,None]*(kernel[...,:3]-kernel[...,1:])
            centers.append(center+choose(diff,0.).sum(-1))
        lo,hi=centers
        m=np.minimum(self.parent[:,:,0].min(-1),self.peer[:,:,0].min(-1))
        lo[:,:,0]=np.maximum(lo[:,:,0],self.book.base+np.minimum(0.,m))
        require(lo[:,:,0].min()>0. and (lo<=hi+1.e-11).all(),"joint domain")
        outer=np.maximum(lo*lo,hi*hi)
        inner=np.maximum(np.maximum(lo,-hi),0.)**2
        inner[:,:,0]=-np.log(hi[:,:,0])
        outer[:,:,0]=-np.log(lo[:,:,0])
        return payoff(outer/self.book.scale,p.fee),payoff(inner/self.book.scale,p.fee)

    def state(self,cap,partner):
        # Both cap and partner are denominated in lots, not share fractions.
        require(cap.min()>=-2.e-7 and partner.min()>=-2.e-7 and np.min(cap-partner)>=-2.e-7,"holdings")
        extra=partner[self.leaf]/self.book.ord
        return self.p.state(cap)+np.einsum("ntms,nsm->ntm",self.change,extra)

    def payoff(self,state):
        require(state[:,:,0].min()>0 and state[:,:,0].max()<1.00001,"mass")
        e=state**2
        e[:,:,0]=-np.log(state[:,:,0])
        e/=self.book.scale
        return payoff(e,self.p.fee),e

    def audit(self,cap,part):
        for a in (cap,part):
            require(a.dtype==np.int64 and a.min()>=0,"lots")
            self.collapse(a)
        require(np.all(cap>=part) and all(np.array_equal(cap.sum(t),self.org.sum(t)) for t in (1,2)),"margins")
        state=self.state(cap,part)
        parent=((cap-part)/self.book.ord)[self.leaf]
        partner=(part/self.book.ord)[self.leaf]
        prob=self.book.base+np.einsum("nts,ns->nt",self.parent[:,:,0],parent[:,:,0])+np.einsum(
            "nts,ns->nt",self.peer[:,:,0],partner[:,:,0])
        pred=self.book.init-self.book.y[:,None]+(
            parent[:,:,1:]*self.parent[:,3,1:,:].transpose(0,2,1)+
            partner[:,:,1:]*self.peer[:,3,1:,:].transpose(0,2,1)).cumsum(1)
        require(max(np.max(abs(prob-state[:,:,0])),np.max(abs(pred-state[:,:,1:])))<2.e-12,"direct revaluation")
        return self.payoff(state)


class Partnership(Mix):
    def __init__(self,market,groups):
        super().__init__(market.p,groups)
        self.market=market
        lo,hi=market.box()
        self.lo,self.hi=lo,hi
        l,h=self.interval(lo-1.e-10),self.interval(hi+1.e-10)
        self.slopes=self.links([[u[0],v[1]] for u,v in zip(l,h,strict=True)])
        self.z=market.nodes*4
        self.index=groups[:,None,None]*self.z+market.modes
        self.totals=market.scheduled[market.all]
        self.dual_checks=[]
        self.prices=market.book.ord
        lots=market.collapse(market.on)
        self.rem=((DEN-np.gcd(lots,DEN))/(DEN*self.prices)).ravel()

    def position(self,w,joint):
        p=self.p
        a=self.market
        if joint:
            cap=p.real(w[:p.n])
            b=w[p.n:].reshape(-1,4)[a.at]*self.prices
        else:
            cap=a.on
            b=cap*w
        return a.state(cap,b)

    def grad(self,r,joint):
        # r[n,t,m] multiplies the change in the delivered state.
        p=self.p
        dz=np.einsum("ntm,ntms->nsm",r,self.market.change)
        gz=np.bincount(self.index.ravel(),weights=dz.ravel(),minlength=self.m*self.z).reshape(
            self.m,self.z)/self.count[:,None]
        if not joint:
            grouped=(gz.reshape(self.m,-1,4)*self.market.scheduled).sum(1)
            margin=np.maximum(-gz,0.)@self.rem
            return np.column_stack((grouped,margin))
        gx=self.combine(np.einsum("ntm,ntmk->nk",r,p.jac))
        return np.hstack((gx,gz))

    def prices_at(self,y,e):
        a=utility(y,self.brow)-utility(self.y,self.brow)
        moving,adj=self.cone(a,self.slopes)
        fixed=self.average((utility(y,BASE)-utility(self.y,BASE)).mean(1))
        loss=np.stack([self.average(x) for x in ((self.e-e).mean(1)/8.).T],1)
        return np.r_[fixed,moving,loss.T.ravel()],adj

    def cuts(self,w,joint):
        state=self.position(w,joint)
        y,e=self.market.payoff(state)
        require((y>=self.lo-1.e-10).all() and (y<=self.hi+1.e-10).all(),"global range")
        v,adj=self.prices_at(y,e)
        de=-2.*state
        de[:,:,0]=1./state[:,:,0]
        de/=self.market.book.scale
        active=(e==e.max(-1,keepdims=True)).astype(float)
        active/=active.sum(-1,keepdims=True)
        dy=de*(.125+.5*active)
        gradients=[self.grad(dy*der(y,BASE)[...,None]/4.,joint),
                   self.grad(dy*(adj*der(y,self.brow))[...,None],joint)]
        for unit in np.eye(4):
            gradients.append(self.grad(de*unit/32.,joint))
        g=np.vstack(gradients)
        require(len(g)==len(v),"cut count")
        if not joint:
            # A common rate settles different lots with different truncation.
            # Allow every possible negative rounding residual in the support.
            return v,g[:,:4],v-g[:,:4]@w+g[:,4]
        return v,g,v-g@w

    def settle(self,w,joint):
        a=self.market
        if joint:
            words,cap=self.p.settle(w[:self.p.n])
            target=w[self.p.n:].reshape(-1,4)[a.at]*self.prices
            lots=np.minimum(cap,np.floor(target).astype(np.int64))
            rates=None
        else:
            words=np.full(self.p.n,DEN)
            cap=a.on
            r=np.floor(w*DEN).astype(np.int64)
            lots=(cap*r)//DEN
            rates=r.tolist()
        return words,cap,lots,rates

    def reprice(self,cap,lots):
        y,e=self.market.payoff(self.market.state(cap,lots))
        fixed=float(self.prices_at(y,e)[0].min())
        post=floor(*self.certify(y,e),"everyone")
        require(fixed<=post+2.e-12,"joint lower bound")
        return fixed,post

    def solve_cuts(self,g,q,joint):
        p=self.p
        a=self.market
        scale=1.e5
        n=g.shape[1]
        objective=np.r_[np.zeros(n),-1.]
        extra=sparse.csr_matrix(np.column_stack((-g*scale,np.ones(len(g)))))
        rhs=q*scale
        if joint:
            layout=sparse.bmat([[sparse.csr_matrix(p.A),sparse.csr_matrix((len(p.A),self.z+1))],
                               [-a.H,sparse.eye(self.z,self.z+1)]],format="csr")
            extra=sparse.vstack((extra,layout),format="csr")
            rhs=np.r_[rhs,p.b,a.offset]
        solution=linprog(objective,A_ub=extra,b_ub=rhs,method="highs",
                         bounds=[(0.,1.)]*n+[(None,None)],
                         options=dict(dual_feasibility_tolerance=1.e-9,primal_feasibility_tolerance=1.e-9))
        if not solution.success:
            return solution.status,None
        weight=np.maximum(-solution.ineqlin.marginals[:len(g)],0.)
        total=weight.sum()
        require(total>0.,"weights")
        weight/=total
        cost=weight@g
        w=np.clip(solution.x[:-1],0.,1.)
        if joint:
            w[:p.n]=p.feasible(w[:p.n])
            cap=a.offset+a.H@w[:p.n]
            require(cap.min()>=-2.e-15,"capacity")
            w[p.n:]=np.minimum(w[p.n:],np.maximum(cap,0.))
            # Eliminate the partner using 0<=z<=offset+Hx. Price the residual
            # over the unit box, irrespective of the solver's objective value.
            mu=np.maximum(-solution.ineqlin.marginals[len(g):len(g)+len(p.A)],0.)/(total*scale)
            premium=np.maximum(cost[p.n:],0.)
            residual=cost[:p.n]+a.H.T@premium-p.A.T@mu
            charge=p.b@mu+a.offset@premium+np.maximum(residual,0.).sum()
        else:
            charge=np.maximum(cost,0.).sum()
        alternate=float(q@weight+charge)
        full=alternate
        if joint:
            nu=np.maximum(-solution.ineqlin.marginals[len(g)+len(p.A):],0.)/(total*scale)
            rx=cost[:p.n]+a.H.T@nu-p.A.T@mu
            rz=cost[p.n:]-nu
            full=float(q@weight+p.b@mu+a.offset@nu+
                       np.maximum(rx,0.).sum()+np.maximum(rz,0.).sum())
        target=float(solution.x[-1]/scale)
        self.dual_checks.append((alternate-target,full-target))
        if abs(full-target)>=1.e-8 or alternate<target-1.e-8:
            raise ArithmeticError(("duality",p.i,joint,alternate,full,target))
        return 0,(w,min(alternate,full),weight)


def candidate(m,words,cap,lots,rates):
    const,post=m.reprice(cap,lots)
    return dict(words=words.tolist(),purchase=m.market.collapse(lots).tolist(),rates=rates,
                minimum=post,fixed=const)


def solve(m,joint,prior,limit=72):
    a=m.market
    if joint:
        x=np.r_[np.ones(m.p.n),np.zeros(m.z)]
    else:
        x=np.zeros(4)
    # The parent is always the first entry. Preserve the predeclared tie order.
    result=prior[0][1]
    method=prior[0][0]
    best=result["minimum"]
    witness=result
    for label,trial in prior:
        if trial["fixed"]>witness["fixed"]:
            witness=trial
        if trial["minimum"]>max(1.e-10,best+1.e-14):
            result,method,best=trial,label,trial["minimum"]
    count=0
    upper=float("inf")
    g=None
    average=None
    lower=witness["fixed"]
    continuous=-1.e9
    for step in range(limit):
        v,grad,intercept=m.cuts(x,joint)
        continuous=max(continuous,float(v.min()))
        if g is None:
            g,q=grad,intercept
            count=len(v)
        else:
            idx=np.argsort(v,kind="stable")[:20]
            keep=w>1.e-14
            keep[:len(v)]=True
            keep[-40:]=True
            g=np.vstack((g[keep],grad[idx]))
            q=np.r_[q[keep],intercept[idx]]
            count+=len(idx)
        status,details=m.solve_cuts(g,q,joint)
        if status:
            break
        x,ub,w=details
        upper=min(ub,upper)
        average=x if average is None else .75*average+.25*x
        for tag,z in (("actual",x),("mean",average)):
            choice=candidate(m,*m.settle(z,joint))
            if choice["fixed"]>lower:
                lower=choice["fixed"]
                witness=choice
            if choice["minimum"]>max(1.e-10,best+1.e-14):
                result,method,best=choice,tag+str(step),choice["minimum"]
        require(upper>=max(lower,continuous)-1.e-9,"candidate and support")
        if upper-lower<max(2.e-9,.01*upper):
            break
    alt,full=np.asarray(m.dual_checks).T
    audit=dict(alternate_min=float(alt.min()),alternate_max=float(alt.max()),
               loose=int((np.abs(alt)>=1.e-8).sum()),dual_gap=float(abs(full).max()))
    m.dual_checks.clear()
    prices=dict(steps=step+1,audit=audit,source=method,planes=count,status=status,
                upper=upper if np.isfinite(upper) else None,lower=lower,continuous=continuous,
                gap=upper-lower if np.isfinite(upper) else None,
                witness=dict(words=witness["words"],purchase=witness["purchase"],rates=witness["rates"]))
    return result,prices


def experiment(book,i,g,frozen,limit=72):
    a=Purchase(book,i)
    m=Partnership(a,g)
    choices={}
    for k,r in (("parent",0.),("partner",1.),("half",.5)):
        choices[k]=candidate(m,*m.settle(np.full(4,r),False))
    require(abs(choices["parent"]["minimum"])<1.e-12,"zero")
    w=np.array(frozen["reports"][i]["everyone"]["settled"])
    z,cap=m.p.settle(w/DEN)
    require(np.array_equal(w,z),"schedule")
    choices["single"]=candidate(m,z,cap,np.zeros_like(cap),None)
    require(abs(choices["single"]["minimum"]-frozen["reports"][i]["everyone"]["minimum"])<2.e-12,"prior")
    choices["constant"],plain=solve(m,False,[(x,choices[x]) for x in NAMES[:3]],limit)
    choices["joint"],joint=solve(m,True,[(x,choices[x]) for x in NAMES[:5]],limit)
    for c in choices.values():
        words=np.array(c["words"])
        settled,cap=m.p.settle(words/DEN)
        part=np.array(c["purchase"])[a.at]
        require(np.array_equal(settled,words),"settled")
        a.audit(cap,part)
    return dict(parent=i,partner=peer(i),choices=choices,constant=plain,joint=joint)


@torch.no_grad()
def train():
    out=Path("provider-training.json")
    require(not out.exists(),"new")
    t=time.monotonic()
    frozen=read("level-training.json")
    check_sources(frozen)
    g=training_groups()
    net,panel,_=initialize(False)
    book=Book(net,panel,Law(panel.tree))
    collection={}
    for i in (*INDEX[5:],*INDEX[:5]):
        q=experiment(book,i,g,frozen)
        collection[i]=q
        if os.environ.get("PURCHASE_PARTS"):
            path=Path(os.environ["PURCHASE_PARTS"])/f"fit-{i}.json"
            with path.open("x") as part:
                print(json.dumps(q,allow_nan=False,sort_keys=True,separators=(",",":")),file=part)
        print(i,q["joint"]["audit"],q["choices"]["joint"]["minimum"],q["joint"]["gap"],time.monotonic()-t,flush=True)
    reports=[collection[j] for j in INDEX]
    paths=("PROVIDER.md","provider.py","level-training.json","mixture.py","two_pair.py","fluid.py",
           "tree_policy.py","tree_risk.py","MIXTURE_LEVEL.md","tree_safe_eval.py")
    data=dict(reports=reports,codes=codes(panel),dates=panel.tree.width,denominator=DEN,
              seconds=time.monotonic()-t,sources={k:digest(k) for k in paths})
    with out.open("x") as f:
        print(json.dumps(data,allow_nan=False,sort_keys=True,separators=(",",":")),file=f)


if __name__=="__main__":
    train()
