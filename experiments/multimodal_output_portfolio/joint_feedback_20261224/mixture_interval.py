"""Verify post-settlement improvements over every common mixture by outward arithmetic."""
import time
from pathlib import Path
import sys

from fluid_interval import I, Groups, np, stack
from fluid_enclose import Fixed, BASE, grad, U, V, packed
from test_fluid_interval import platform
from mixture import (VARIANTS,training_groups,initialize,torch,Law,Book,Pairs,DEN,read,digest,dump,
                     codebook,require,check_sources)


class Pool:
    """Group records by the observed joint support only. Skip zero mass pairs."""
    def __init__(self,g,h):
        self.width=int(h.max())+1
        keys,idx=np.unique(g*self.width+h,return_inverse=True)
        self.rows=Groups(idx)
        self.person,self.node=divmod(keys,self.width)
        self.persons=Groups(self.person)
        self.n=self.rows.size

    def range(self,x):
        lo=np.full(self.width,np.inf)
        hi=-lo
        np.minimum.at(lo,self.node,x.l)
        np.maximum.at(hi,self.node,x.h)
        return I(lo,hi).checked()


class Enclose:
    def __init__(self,p,g):
        self.p=p
        self.s=Fixed(p)
        self.h=p.l.tree.raw
        self.raw=Groups(g)
        self.group=[Pool(g,h) for h in self.h]
        self.ascend=[]
        for t in range(3):
            a=self.group[t]
            b=self.group[t+1]
            ids=b.person*a.width+p.l.parent[t][b.node]
            u,idx=np.unique(ids,return_inverse=True)
            require(np.array_equal(u,a.person*a.width+a.node),"observed parent")
            self.ascend.append(Groups(idx))
        self.b=[(I(3)+12.*I(x.double().numpy()))/20. for x in p.l.tree.bits]
        self.parent=[BASE]+[self.b[t][p.l.parent[t]] for t in range(3)]
        self.beta=stack([v[h] for v,h in zip(self.b,self.h)],1)
        self.y,self.e=self.physical(p.book.on[p.i])
        self.support=self.ranges(self.y)

    def physical(self,cap):
        e=self.s.errors(self.s.state(cap))
        return self.s.reward(e),e

    def ranges(self,y):
        # U and V are increasing, so evaluate only the two endpoints.
        r=[None]*4
        for t in (3,2,1,0):
            pool=self.group[t]
            b=self.beta[:,t]
            value=U(y[:,t],b)
            if t<3:
                a=r[t+1][self.h[t+1]]
                child=I(U(I(a.l),b).l,U(I(a.h),b).h)
                value=(value+(3.-t)*child)/(4.-t)
            price=pool.range(pool.rows.mean(value))
            r[t]=I(V(I(price.l),self.b[t]).l,V(I(price.h),self.b[t]).h).checked()
        return r

    def ratio(self,node,t):
        a=self.support[t]
        z=[I(np.minimum(node.l,a.l)),I(np.maximum(node.h,a.h))]
        q=[(grad(v,self.parent[t])/grad(v,self.b[t])).checked() for v in z]
        return I(np.minimum(q[0].l,q[1].l),np.maximum(q[0].h,q[1].h))

    def lower(self,y):
        ranges=self.ranges(y)
        delta=U(y,self.beta)-U(self.y,self.beta)
        prev=None
        for t in (3,2,1,0):
            s=self.group[t]
            slope=self.ratio(ranges[t],t)[s.node]
            a=s.rows.sum(delta[:,t])
            if t<3:
                a=(a+(3.-t)*self.ascend[t].sum(prev))/(4.-t)
            # K(x)=min(l*x,u*x). Both l and u are outward bounds.
            prev=(I(slope.l)*a).minimum(I(slope.h)*a).checked()
        return (self.group[0].persons.sum(prev)/self.raw.size).checked()

    def check(self,z,kind):
        require(len(z)==self.p.n and all(isinstance(t,int) and 0<=t<=DEN for t in z),"word")
        words,cap=self.p.settle(np.array(z)/DEN)
        require(np.array_equal(words,z),"settled")
        if np.array_equal(cap,self.p.book.on[self.p.i]):
            return dict(constant=0.,recursive=0.,individual=[0.]*4,average=[0.]*4,minimum=0.,same=True)
        y,e=self.physical(cap)
        fixed=self.raw.mean((U(y,BASE)-U(self.y,BASE)).sum(1)/4.)
        moving=self.lower(y)
        h=(self.raw.sum((self.e-e).sum(1)/32.)/self.raw.size[:,None]).checked()
        r=float(moving.l.min())
        f=float(fixed.l.min())
        avg=((h.sum(0)/len(self.raw.size)).checked()).l.tolist()
        personal=h.l.min(0).tolist()
        lo=min(r,f)
        if kind=="everyone":
            lo=min(lo,*personal)
        if kind=="average":
            lo=min(lo,*avg)
        return dict(constant=f,recursive=r,individual=personal,average=avg,minimum=lo,same=False)


@torch.no_grad()
def run(prefixes):
    out=Path("mixture-enclosure.json")
    require(not out.exists(),"new")
    platform()
    start=time.monotonic()
    g=training_groups()
    net,panel,_=initialize(False)
    book=Book(net,panel,Law(panel.tree))
    fits={n:read(n+"-training.json") for n in prefixes}
    for record in fits.values():
        check_sources(record)
        require(record["codes"]==codebook(panel) and record["denominator"]==DEN,"identity")
    results=[]
    for i in range(24):
        p=Pairs(book,i)
        checker=Enclose(p,g)
        row={}
        for n,fit in fits.items():
            d={}
            for k in VARIANTS:
                item=fit["reports"][i][k]
                d[k]=q=checker.check(item["settled"],k)
                require(q["same"]==(item["minimum"]==0.),"same book")
                require(abs(q["minimum"]-item["minimum"])<1.e-10,"independent arithmetic")
            row[n]=d
        results.append(row)
        print(i,[(n,min(a["minimum"] for a in row[n].values())) for n in fits],time.monotonic()-start,flush=True)
    names=("mixture_interval.py","mixture.py","two_pair.py","tree_policy.py","fluid_enclose.py","fluid.py",
           "fluid_interval.py","test_fluid_interval.py",*(n+"-training.json" for n in fits))
    dump(out,dict(reports=results,seconds=time.monotonic()-start,sources={k:digest(k)for k in names}))


if __name__=="__main__":
    run(("mixture","level"))
