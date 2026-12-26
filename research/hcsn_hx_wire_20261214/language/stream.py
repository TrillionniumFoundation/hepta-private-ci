"""Normalized, one-step-at-a-time inference and direct online weight updates."""
import hashlib
import json
import sys
from time import perf_counter as now
import numpy as np
from adapt import checkpoint,restore,continuation
from run_direct import run

def compile_fixed(ns,x,alphabet,variant="pruned"):
    # Conditional reproducer, using the already selected validation settings.
    f=ns['make_coder']()
    code,stats=ns['through'](f,x[:-1])
    targets=x[1:].astype(np.uint64)
    full=[ns['fit_level'](code,targets,k) for k in range(1,7)]
    prior=np.bincount((full[0][0]&127).astype(int),minlength=alphabet)+.5
    prior/=prior.sum()
    tables=[]
    for k in range(6):
        tab=full[k] if k==5 else continuation(full,k)
        if variant=="pruned" and k>=2:
            keep=np.repeat(tab[4]>=3,tab[3])
            tables.append((tab[0][keep],tab[1][keep]))
        else:
            tables.append(tab)
    return f,checkpoint(prior,tables),stats

class Model:
    def __init__(self,packed):
        self.base,self.tables=restore(packed)
        self.d=.9
        self.lam=np.array([.5,2.,8.,32.,128.]).reshape(1,5,1)
        self.reset()

    def reset(self):
        self.state={}
        self.logw=np.zeros(31)
        self.pending=None

    def predict(self,wire_key,t):
        if self.pending is not None:
            raise ValueError("observation required")
        keys=[]
        p=self.base
        for order in range(1,min(t+1,8)+1):
            r=1<<(7*order)
            row=int(wire_key)&(r-1)
            if order<=len(self.tables):
                ks,c,_,_,_=self.tables[order-1]
                a,b=ks.searchsorted([np.uint64(row<<7),np.uint64((row+1)<<7)])
                if b>a:
                    n=float(c[a:b].sum())
                    p=p*(self.d*(b-a)/n)
                    p[ks[a:b]&127]+=(c[a:b]-self.d)/n
            if order>=2:
                keys.append(r+row)
        static=p
        q=np.broadcast_to(p,(6,5,len(p))).copy()
        for j,key in enumerate(keys,1):
            if key in self.state:
                old=self.state[key]
                q[:j]=(old+self.lam*q[:j])/(old.sum()+self.lam)
        mat=np.vstack((p,.9*q.reshape(30,-1)+.1*p))
        w=np.exp(self.logw-self.logw.max())
        out=(w/w.sum())@mat
        self.pending=mat,keys
        return static,out

    def observe(self,target):
        if self.pending is None or not 0<=target<len(self.base):
            raise ValueError("invalid online edit")
        mat,keys=self.pending
        self.logw+=np.log(mat[:,target])
        self.logw-=self.logw.max()
        for key in keys:
            if key not in self.state:
                self.state[key]=np.zeros(len(self.base),np.int64)
            self.state[key][target]+=1
        self.pending=None

def main(path=None):
    ns=run(path)
    parts,v=ns['corpus']()
    t=now()
    f,blob,stats=compile_fixed(ns,parts[0],v)
    result=dict(build_s=now()-t,hash=ns["HASH"],checkpoint=len(blob),
                sha256=hashlib.sha256(blob).hexdigest(),train=stats)
    model=Model(blob)
    test=parts[2]
    n=(len(test)-1)//128*128
    codes,_=ns['through'](f,test[:n])
    t=now()
    errors=[]
    gap=0.
    peak=0
    for j,w in enumerate(codes):
        if j%128==0:
            model.reset()
        stat,p=model.predict(w,j%128)
        gap=max(gap,abs(p.sum()-1.),abs(stat.sum()-1.))
        target=int(test[j+1])
        errors.append((-np.log2(stat[target]),-np.log2(p[target])))
        model.observe(target)
        peak=max(peak,len(model.state))
    loss=np.array(errors)
    assert np.isfinite(loss).all() and gap<1e-12
    assert (loss.reshape(-1,128,2).sum(1)@[-1.,1.]).max()<=np.log2(31)+1.e-8
    result.update(test_tokens=n,static_bpc=float(loss[:,0].mean()),
                  streaming_bpc=float(loss[:,1].mean()),score_all_s=now()-t,
                  peak_count_rows=peak,normalization_error=float(gap))
    # Free-running generation with an integer seed, without corpus text in artifacts.
    rng=np.random.default_rng(521)
    samples=[0]
    for i in range(512):
        if i%128==0:
            model.reset()
        # Recompute the sender only from the current, incomplete generated block.
        z,_=ns['through'](f,np.array(samples[-(i%128+1):],np.int64))
        _,p=model.predict(int(z[-1]),i%128)
        a=rng.choice(v,p=p)
        model.observe(a)
        samples.append(int(a))
    result["sample"]=dict(length=len(samples)-1,unique=len(set(samples[1:])),
                          id_hash=hashlib.sha256(bytes(samples[1:])).hexdigest())
    return result

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),indent=2))
