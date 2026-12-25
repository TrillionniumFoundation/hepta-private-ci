"""Lower differences for fixed mixtures of group laws, with a common feedback policy."""
import os
import runpy
from pathlib import Path
import time

import numpy as np
from scipy.optimize import linprog

from fluid import (BASE,Law,Book,codebook,digest,dump,der,initialize,inverse,payoff,read,
                   require,torch,utility,DEN,DESIGN,check_sources)
from two_pair import Pairs
from pooled_data import load,quantize
from tree_risk import data,CUTOFF
from tree_exit_eval import price,weights

VARIANTS=("utility","average","everyone")


def training_groups():
    root=Path(os.environ["GRID_ROOT"])
    d=load(root,"train")
    ids=d["ids"]
    rng=np.random.default_rng(90271)
    take=np.concatenate([rng.choice(np.flatnonzero(ids==g),384,replace=False) for g in np.unique(ids)])
    rng.shuffle(take)
    a=quantize(d,take)
    import base64,lzma
    packed=runpy.run_path(str(root/"tree_public.py"))["PUBLIC_NUMBERS"]
    raw=np.frombuffer(lzma.decompress(base64.b64decode(packed)),dtype=np.uint8).reshape(22,-1).T
    require(len(a)==CUTOFF==7680 and np.array_equal(raw[:CUTOFF],a),"original records")
    _,group,n=np.unique(ids[take],return_counts=True,return_inverse=True)
    require(len(n)==20 and np.all(n==384),"training coverage")
    return group


class Mix:
    def __init__(self,p,groups):
        self.p=p
        self.l=l=p.l
        self.g=groups
        self.count=np.bincount(groups)
        self.m=len(self.count)
        require(len(groups)==l.n and min(self.count)>0,"nonempty empirical laws")
        self.key=[]
        self.size=[]
        self.beta=[]
        self.parent=[]
        for t,h in enumerate(l.tree.raw):
            key=h+l.tree.width[t]*groups
            self.key.append(key)
            self.size.append(self.pool(t,np.ones(l.n)))
            self.beta.append(l.beta[t])
            self.parent.append(np.full(len(l.beta[t]),BASE) if not t else l.beta[t-1][l.parent[t-1]])
        self.brow=np.stack([b[h] for b,h in zip(self.beta,l.tree.raw)],1)
        self.y,self.e=self.score(p.book.on[p.i])
        self.baseline=self.interval(self.y)
        self.anchor=self.links(self.baseline)
        self.maps=self.g[:,None]*p.n+p.map

    def score(self,amt):
        y,e,_,_=self.p.book.rewards(amt[None])
        return y[0],e[0]

    def pool(self,t,v):
        n=self.l.tree.width[t]
        return np.bincount(self.key[t],weights=v,minlength=self.m*n).reshape(self.m,n)

    def interval(self,y):
        # Conditional values of every fixed mixture lie in these intervals.
        rows=[None]*4
        for t in (3,2,1,0):
            h=self.l.tree.raw[t]
            b=self.beta[t][h]
            o=utility(y[:,t],b)
            ends=[]
            for i in (0,1):
                s=o
                if t<3:
                    z=rows[t+1][i][self.l.tree.raw[t+1]]
                    s=(o+(3.-t)*utility(z,b))/(4.-t)
                k=self.size[t]
                v=self.pool(t,s)/np.maximum(k,1.)
                if i:
                    upper=np.where(k>0,v,-np.inf).max(0)
                    ends.append(inverse(upper,self.beta[t]))
                else:
                    lower=np.where(k>0,v,np.inf).min(0)
                    ends.append(inverse(lower,self.beta[t]))
            require(np.all(ends[0]<=ends[1]+1.e-10),"support")
            rows[t]=ends
        return rows

    def links(self,other):
        bounds=[]
        for t,a in enumerate(other):
            u=self.baseline[t]
            x=np.stack((np.minimum(a[0],u[0])-1.e-11,np.maximum(a[1],u[1])+1.e-11))
            slope=der(x,self.parent[t])/der(x,self.beta[t])
            bounds.append((slope.min(0),slope.max(0)))
        return bounds

    def cone(self,delta,slopes):
        # Coefficients of the unnormalized difference in each group. No
        # child posterior is replaced by an unconditional group weight.
        lam=[None]*4
        for t in (3,2,1,0):
            d=self.pool(t,delta[:,t])
            if t<3:
                h=self.l.parent[t]
                roll=np.zeros_like(d)
                np.add.at(roll.T,h,z.T)
                d+=(3.-t)*roll
            d/=4.-t
            lo,hi=slopes[t]
            lam[t]=np.where(d>=0.,lo,hi)
            z=lam[t]*d
        v=z.sum(1)/self.count
        # Every path gets 1/4 from the four possible maturities.
        multipliers=np.stack([lam[t][self.g,h] for t,h in enumerate(self.l.tree.raw)],1)
        return v,multipliers.cumprod(1)/4.

    def average(self,v):
        return np.bincount(self.g,weights=v)/self.count

    def certify(self,y,e):
        price=self.interval(y)
        links=self.links(price)
        da=utility(y,self.brow)-utility(self.y,self.brow)
        moving,adj=self.cone(da,links)
        fixed=self.average((utility(y,BASE)-utility(self.y,BASE)).mean(1))
        losses=np.stack([self.average(x) for x in ((self.e-e).mean(1)/8.).T],1)
        require(np.max(abs(moving-self.average((adj*da).sum(1))))<1.e-12,"slope products")
        return fixed,moving,losses

    def combine(self,v):
        return np.bincount(self.maps.ravel(),weights=v.ravel(),
                           minlength=self.p.n*self.m).reshape(self.m,self.p.n)/self.count[:,None]

    def linearize(self):
        p=self.p
        state=p.state(p.book.on[p.i])
        derivative=-2.*state
        derivative[:,:,0]=1./state[:,:,0]
        de=derivative[...,None]*p.jac/p.book.scale[:,None]
        active=(self.e==self.e.max(-1,keepdims=True)).astype(float)
        require(active.sum(-1).max()==1,"unique worst head for directional oracle")
        dy=np.einsum("ntm,ntmk->ntk",.125+.5*active,de)
        self.loss=np.stack([self.combine(v.mean(1)/8.) for v in de.transpose(2,0,1,3)],1)
        self.fixed=self.combine((dy*der(self.y,BASE)[...,None]).mean(1))
        self.moving=dy*der(self.y,self.brow)[...,None]

    def directional(self,dx):
        delta=np.einsum("ntk,nk->nt",self.moving,dx[self.p.map])
        lower,adj=self.cone(delta,self.anchor)
        face=self.combine(np.einsum("nt,ntk->nk",adj,self.moving))
        require(np.max(abs(face@dx-lower))<1.e-11,"selected affine support")
        return lower,face


def heads(loss,key):
    if key=="utility":
        return None
    return loss.mean(0) if key=="average" else loss


def floor(fixed,moving,loss,key):
    z=min(fixed.min(),moving.min())
    h=heads(loss,key)
    return float(min(z,h.min()) if h is not None else z)


def gradient_floor(mix,dx,variant):
    v,face=mix.directional(dx)
    return floor(mix.fixed@dx,v,mix.loss@dx,variant),v,face


def solve(mix,variant,limit=64):
    p=mix.p
    scale=1.e5
    # A cut is an upper support of the lower directional improvement.
    rows=[mix.fixed]
    c=heads(mix.loss,variant)
    if c is not None:
        rows.append(c.reshape(-1,p.n))
    rows.append(mix.directional(np.zeros(p.n))[1])
    best=0.
    gap=upper=float("inf")
    dx=np.zeros(p.n)
    status=None
    rem=p.b-p.A.sum(1)
    require(min(rem,default=0.)>=-1.e-14,"reference inventory")
    for step in range(1,limit+1):
        g=np.vstack(rows)
        a=np.zeros((len(g)+len(rem),p.n+1))
        a[:len(g),:-1]=-g*scale
        a[:len(g),-1]=1.
        a[len(g):,:-1]=p.A
        res=linprog(np.r_[np.zeros(p.n),-1.],A_ub=a,b_ub=np.r_[np.zeros(len(g)),rem],
                    bounds=[(-1.,0.)]*p.n+[(None,None)],method="highs",
                    options=dict(dual_feasibility_tolerance=1.e-9,primal_feasibility_tolerance=1.e-9))
        status=int(res.status)
        if not res.success:
            break
        raw=res.x[:-1]
        require(np.min(raw)>=-1.-1.e-8 and raw.max()<=1.e-8 and
                np.max(p.A@raw-rem,initial=0.)<1.e-8,"primal")
        candidate=p.feasible(1.+raw)-1.
        v,component,support=gradient_floor(mix,candidate,variant)
        if v>best:
            best,dx=v,candidate
        # Normalize nonnegative multipliers and independently price the residual
        # over [-1,0]^n. Never infer an upper bound from solver status.
        dual=np.maximum(-res.ineqlin.marginals,0.)
        total=dual[:len(g)].sum()
        require(total>0.,"dual mass")
        w=dual[:len(g)]/total
        mu=dual[len(g):]/(scale*total)
        bound=rem@mu+np.maximum(p.A.T@mu-w@g,0.).sum()
        upper=min(upper,float(bound))
        gap=upper-best
        require(gap>=-1.e-10,"directional weak duality")
        if gap<1.e-10:
            break
        ids=component<res.x[-1]/scale-1.e-12
        if not ids.any():
            break
        rows.append(support[ids])
    return dx,dict(value=best,upper=upper if np.isfinite(upper) else None,iterations=step,status=status,
                   cuts=len(g),resolved=bool(gap<1.e-10))


def search(mix,variant):
    dx,info=solve(mix,variant)
    p=mix.p
    values=[]
    winner=0
    best=0.
    words=np.full(p.n,DEN)
    for j in range(11):
        x=1.+dx/(1<<j)
        z,cap=p.settle(x)
        y,e=mix.score(cap)
        fixed,moving,h=mix.certify(y,e)
        v=floor(fixed,moving,h,variant)
        values.append(dict(floor=v,constant=float(fixed.min()),recursive=float(moving.min()),
                           loss_min=h.min(0).tolist(),loss_average=h.mean(0).tolist(),
                           trades=int((z!=DEN).sum())))
        if v>max(1.e-10,best+1.e-14):
            best,winner,words=v,1<<j,z
    return dict(linear=info,path=values,denominator=winner,minimum=best,settled=words.tolist())


@torch.no_grad()
def train():
    out=Path("mixture-training.json")
    require(not out.exists(),"new")
    begin=time.monotonic()
    group=training_groups()
    net,panel,_=initialize(False)
    book=Book(net,panel,Law(panel.tree))
    frozen=read("two-training.json")
    check_sources(frozen)
    require(codebook(panel)==frozen["codes"],"training tree")
    reports=[]
    for i in range(len(DESIGN)):
        m=Mix(Pairs(book,i),group)
        m.linearize()
        row={}
        for k in VARIANTS:
            record=search(m,k)
            row[k]=record
            print(i,k,record["linear"],record["denominator"],record["minimum"],time.monotonic()-begin,flush=True)
        reports.append(row)
    names=("mixture.py","MIXTURE.md","two_pair.py","two-training.json","tree-policy-plans.json","fluid.py",
           "tree_policy.py","pooled_data.py","tree_risk.py")
    dump(out,dict(reports=reports,codes=frozen["codes"],dates=frozen["dates"],denominator=DEN,groups=20,
                  seconds=time.monotonic()-begin,sources={k:digest(k) for k in names}))


if __name__=="__main__":
    train()
