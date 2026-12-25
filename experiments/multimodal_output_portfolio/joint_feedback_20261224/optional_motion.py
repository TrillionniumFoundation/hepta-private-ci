"""Subtree exercise pricing for a coarse decision, an optional refinement and a single paid model pass."""
import os
import json
from pathlib import Path
import time
import runpy
import base64
import lzma

import numpy as np
from scipy.sparse import csr_matrix

from tree_policy import utility as U, inverse as V, BASE,require,digest,dump,read,check_sources
from motion_bits import Finer,Extra,CUTOFF,BATCH_FITS,compatible,torch,fingerprint
from tree_reserve import reconstruct

CLOCKS=("gate","refined","commit")
RISKS=("constant","recursive")
COST=(0,1,4,16,64,256)
ACTS=("decline","send","suppress","static","buy","optional")
HIGH=[j for j,c in enumerate(BATCH_FITS) if c[2]=="high"]


def market():
    root=Path(os.environ["GRID_ROOT"])
    a=read("motion-source.json")
    check_sources(a)
    r=read("motion-training.json")
    require(digest(root/"motion_public.py")==a["program"] and digest(root/"motion-weights.pt")==r["checkpoint"],
            "program")
    encoded=runpy.run_path(str(root/"motion_public.py"))["PUBLIC_NUMBERS"]
    train=np.frombuffer(lzma.decompress(base64.b64decode(encoded)),np.uint8).reshape(22,-1).T[:CUTOFF].copy()
    torch.set_num_threads(1)
    net=Extra(Finer(reconstruct(train,train),slice(CUTOFF,None),"cpu"),"cpu")
    net.load_state_dict(torch.load(root/"motion-weights.pt",map_location="cpu",weights_only=True))
    require(fingerprint(net)==r["final"],"weights")
    net.eval()
    return net,train


def first(a):
    keys,idx=np.unique(a,return_index=True)
    require(np.array_equal(keys,np.arange(len(keys))),"ordered partition")
    return idx


class Signals:
    def __init__(self,p):
        self.g=p.old.raw
        self.r=p.tree.raw
        self.bit=np.stack([v[self.r[t]].double().numpy() for t,v in enumerate(p.tree.bits)],1)
        x=p.features.numpy()[self.r[-1]]
        u=x[:,0,:4].argmax(1)
        for t in range(3):
            color=(x[:,t,4:8]@[1,2,4,8]).astype(int)
            u=32*u+2*color+self.bit[:,t].astype(int)
        b=2*(x[:,2,12]>0)+(x[:,2,13]>0)
        self.codes=[]
        for group,key in ((self.g[2],u),(self.r[2],4*u+b)):
            ids=key[first(group)]
            require(np.array_equal(ids[group],key) and len(set(ids.tolist()))==len(ids),"measurable")
            self.codes.append(ids.tolist())


@torch.no_grad()
def delivery(net,train,raw):
    panel=Finer(reconstruct(train,raw),slice(CUTOFF,None),"cpu")
    signals=Signals(panel)
    arrays=[]
    cache=[]
    for k in (0,1):
        net.blind=not k
        d=net.deliver(panel,True,"on")
        compatible(net,panel,d)
        if not k:
            for v in d:
                for t in (2,3):
                    g=panel.old.raw[t][panel.tree.first]
                    z=v[HIGH,:,t]
                    require(torch.equal(z,z[:,first(g)[g]]),"declining measurability")
        arrays.append([v[HIGH].double().numpy() for v in net.price(panel,True,"on")])
        cache.append(d)
    net.blind=False
    for a,b in zip(cache[0],cache[1]):
        require(torch.equal(a[:,:,:2],b[:,:,:2]),"causality")
    require(torch.equal(cache[0][0].sum(2),cache[1][0].sum(2)) and
            np.array_equal(arrays[0][2],arrays[1][2]),"same payments")
    y,e,c,q=[np.stack(z)for z in zip(*arrays)]
    require(np.array_equal(y[0,:,:,:2],y[1,:,:,:2]),"prior delivery")
    return signals,y,e,c[0],q


class Reduce:
    """A map for conditional means. Irrelevant zero mass cells return zero."""
    def __init__(self,g,w,m=None):
        self.g=np.asarray(g)
        self.size=int(g.max())+1 if m is None else m
        self.prob=np.bincount(g,weights=w,minlength=self.size)
        q=np.divide(w,self.prob[g],out=np.zeros_like(w),where=self.prob[g]>0.)
        self.average=csr_matrix((q,(g,np.arange(len(g)))),shape=(self.size,len(g)))

    def __call__(self,x):
        return (self.average@x.T).T


class Price:
    def __init__(self,s,y,w,risk):
        self.s=s
        self.y=y
        self.risk=risk
        self.w=w
        require(abs(w.sum()-1.)<1.e-12 and w.min()>=0. and len(w)==y.shape[2],"weights")
        self.g=[Reduce(t,w)for t in s.g]
        self.r=[Reduce(t,w)for t in s.r]
        c2=self.g[2]
        f2=self.r[2]
        self.n=len(y[0])
        self.ix=first(f2.g)
        self.cx=first(c2.g)
        self.parent=c2.g[self.ix]
        require(np.array_equal(self.parent[f2.g],c2.g),"purchase filtration")
        self.pool=Reduce(self.parent,f2.prob,c2.size)
        self.step=Reduce(s.g[1][self.cx],c2.prob,self.g[1].size)
        self.root=Reduce(s.g[0][first(s.g[1])],self.g[1].prob,self.g[0].size)
        self.b=.15+.6*s.bit if risk=="recursive" else np.full_like(s.bit,BASE)
        self.b0,self.b1,self.b2,self.b3=[self.b[first(g),t]for t,g in enumerate(s.g)]
        self.before=self.b[self.cx,1]
        self.start=self.g[0](U(y[0,:,:,0],self.b[:,0]))
        self.early=self.g[1](U(y[0,:,:,1],self.b[:,1]))
        self.r0=self.b[first(s.g[1]),0]
        self.close=self.stage(self.g,0,0.)
        self.blank=self.stage(self.r,0,0.)

    def stage(self,groups,arm,fee):
        # fee may be a scalar or one proposal per coarse gate and model.
        amount=fee if np.ndim(fee)==0 else fee[:,self.s.g[2]]
        today=self.y[arm,:,:,2]-amount
        final=self.y[arm,:,:,3]-amount
        u=self.b[:,3]
        h=groups[3]
        after=V(h(U(final,u)),u[first(h.g)])[:,h.g]
        b=self.b[:,2]
        return groups[2](.5*(U(today,b)+U(after,b)))

    def choices(self,fee):
        a=self.blank if np.ndim(fee)==0 and fee==0 else self.stage(self.r,0,fee)
        return a,self.stage(self.r,1,fee)

    def clock(self,clock,fine):
        if clock=="gate":
            return self.close,self.pool(fine)
        lifted=self.pool(U(V(fine,self.b2[self.parent]),self.before[self.parent]))
        if clock=="commit":
            return U(V(self.close,self.b2),self.before),lifted
        require(clock=="refined","clock")
        return self.pool(U(V(self.blank,self.b2[self.parent]),self.before[self.parent])),lifted

    def root_value(self,clock,values):
        if clock=="gate":
            values=U(V(values,self.b2),self.before)
        v1=V((self.early+2.*self.step(values))/3.,self.b1)
        v0=V((self.start+3.*self.root(U(v1,self.r0)))/4.,self.b0)
        return V(U(v0,BASE)@self.g[0].prob,BASE)

    def reprice(self,clock,pay,send,offers):
        out=np.where(send,offers[1],offers[0])
        old,option=self.clock(clock,out)
        return self.root_value(clock,np.where(pay,option,old))

    def fit(self,clock,offers):
        a,b=offers
        old,mandatory=self.clock(clock,b)
        _,optional=self.clock(clock,np.maximum(a,b))
        send=b>=a
        yes=np.ones_like(old,bool)
        use=np.ones_like(b,bool)
        values=[self.root_value(clock,z)for z in (old,mandatory)]
        static=values[1]>values[0]+1.e-13
        actions=[(~yes,~use),(yes,use),(yes,~use),(static[:,None]&yes,use),
                 (mandatory>old+1.e-13,use),(optional>old+1.e-13,send)]
        result={}
        for key,(pay,r) in zip(ACTS,actions,strict=True):
            result[key]=(pay,r,self.reprice(clock,pay,r,offers))
        require(np.max(abs(result["static"][2]-np.maximum(*values)))<2.e-12 and
                np.min(result["buy"][2]-result["static"][2])>-2.e-12 and
                np.min(result["optional"][2]-result["buy"][2])>-2.e-12,"nested menus")
        return result


def frontier(p,clock,use):
    def diff(fee):
        a,b=p.choices(fee)
        old,trial=p.clock(clock,np.maximum(a,b) if use else b)
        return trial-old
    initial=diff(0.)
    lo=np.zeros_like(initial)
    hi=np.ones_like(initial)
    for j in range(12):
        bad=diff(hi)>1.e-13
        if not bad.any():
            break
        hi[bad]*=2.
    else:
        raise ArithmeticError("bracket")
    left=initial
    right=diff(hi)
    for j in range(31):
        q=.5*(lo+hi)
        d=diff(q)
        require((left>=d-1.e-12).all() and (d>=right-1.e-12).all(),"monotonic")
        ok=d>1.e-13
        lo,hi=np.where(ok,q,lo),np.where(ok,hi,q)
        left,right=np.where(ok,d,left),np.where(ok,right,d)
    require((right<=1.e-13).all() and ((left>1.e-13)==(initial>1.e-13)).all(),"roots")
    states=[(initial>1.e-13),(initial<-1.e-13)]
    return lo,hi,dict(total=lo.size,exercise=int(states[0].sum()),adverse=int(states[1].sum()),
                     exercise_mass=float(np.mean(states[0]@p.g[2].prob)),
                     adverse_mass=float(np.mean(states[1]@p.g[2].prob)),
                     average=float(np.mean(lo@p.g[2].prob)),maximum=float(lo.max()),
                     width=float(np.max(hi-lo)),worst=float(initial.min()))


def encode(mask):
    return np.packbits(mask,axis=1).tobytes().hex()


def decode(code,m):
    a=np.frombuffer(bytes.fromhex(code),np.uint8).reshape(len(HIGH),-1)
    b=np.unpackbits(a,axis=1,count=m).astype(bool)
    require(encode(b)==code,"canonical")
    return b


def collect(p,clock,offers):
    rows={}
    prev={}
    bounds={}
    prices={}
    for key in ("buy","optional"):
        lo,hi,prices[key]=frontier(p,clock,key=="optional")
        bounds[key]=(lo,hi)
    require((bounds["optional"][1]>=bounds["buy"][0]).all(),"option price")
    for i,offer in offers.items():
        a=p.fit(clock,offer)
        for k in bounds:
            z=a[k][0]
            lo,hi=bounds[k]
            require((np.where(z,hi>=i/256.,lo<=i/256.)).all(),"cutoffs")
            if k in prev:
                require((~z|prev[k]).all(),"exercise ordering")
            prev[k]=z
        rows[str(i)]=dict(pay={k:encode(a[k][0])for k in ("static","buy","optional")},
                          route=encode(a["optional"][1]),ce={k:v[2].tolist()for k,v in a.items()})
    return dict(frontier=prices,rows=rows)


def run():
    start=time.monotonic()
    out=Path("optional-plans.json")
    require(not out.exists(),"new")
    inputs=("OPTIONAL_CLOCK.md","OPTIONAL_MOTION.md","optional_motion.py","motion_bits.py",
            "motion-training.json","motion-source.json","tree_risk.py","tree_reserve.py","tree_policy.py")
    hashes={k:digest(k)for k in inputs}
    net,train=market()
    s,y,*_=delivery(net,train,train)
    results={}
    for risk in RISKS:
        p=Price(s,y,np.full(len(train),1./len(train)),risk)
        offers={i:p.choices(i/256.)for i in COST}
        for clock in CLOCKS:
            k=risk+"-"+clock
            results[k]=collect(p,clock,offers)
            print(k,results[k]["frontier"]["optional"],time.monotonic()-start,flush=True)
    require(all(digest(k)==v for k,v in hashes.items()),"sources")
    dump(out,dict(sources=hashes,codes=s.codes,fits=HIGH,tables=results,seconds=time.monotonic()-start))


if __name__=="__main__":
    run()
