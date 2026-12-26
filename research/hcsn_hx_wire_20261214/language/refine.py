"""Direct pruning with row-deletion diagnostics, and predictable expert mixtures."""
import json,sys,hashlib
import numpy as np
from time import perf_counter as now
from adapt import checkpoint,restore,fit,frozen,mixture
from run_direct import run

def row_values(base,tabs,d,i):
    # Evaluate the lower-order model on each observed key. This is an
    # offline diagnostic. The whole context is present, with no block reset.
    keys,count,ctx,types,totals=tabs[i]
    p=base[keys&127]
    for j,tab in enumerate(tabs[:i]):
        ks,c,a,u,n=tab
        key=keys&((1<<(7*(j+2)))-1)
        s=np.minimum(np.searchsorted(ks,key),len(ks)-1)
        t=np.minimum(np.searchsorted(a,key>>7),len(a)-1)
        p=np.where((key>>7)==a[t],(np.maximum(np.where(ks[s]==key,c[s],0)-d,0)+d*u[t]*p)/n[t],p)
    # Delete one observation in this row only, keeping the backing model frozen.
    c=count.astype(float)
    n=np.repeat(totals,types).astype(float)
    u=np.repeat(types,types)
    q=np.where(n>1,(np.maximum(c-1-d,0)+d*(u-(c==1))*p)/np.maximum(n-1,1.),p)
    val=c*np.log2(q/p)
    starts=np.cumsum(types)-types
    return np.add.reduceat(val,starts)

def prune(ns,base,tabs,d,valid):
    selected=None
    ranked=[row_values(base,tabs,d,i) for i in range(len(tabs))]
    options=[]
    for rule in ("mincount","rowgain","pertype"):
        for level in ((2,3,4,6,8,10,12) if rule=="mincount" else (-1.,0.,.01,.1,.5,1.,2.)):
            trial=[]
            for i,(k,c,a,u,n) in enumerate(tabs):
                score=n if rule=="mincount" else ranked[i]/(u if rule=="pertype" else 1)
                mask=np.repeat(score>=level,u) if i>=2 else np.ones(len(k),bool)
                trial.append((k[mask],c[mask]))
            packed=checkpoint(base,trial)
            if len(packed)>1048000:continue
            p=frozen(ns,*restore(packed),d,valid)
            bpc=float(-np.log2(p).mean())
            options.append((bpc,len(packed),rule,level))
            if selected is None or bpc<selected[0]:
                selected=(bpc,packed,rule,level)
    assert selected is not None
    return selected,options

def promote(codes,y,static,carry):
    # One expert per minimum retained suffix length and concentration.
    # The first expert remains frozen. Each adaptive expert also has a
    # pointwise 10% hedge against vanishing mass on an unexpected token.
    ds=np.array([.5,2.,8.,32.,128.])
    mat=np.empty((len(y),1+6*len(ds)))
    mat[:,0]=static
    counts={}
    totals={}
    peak=0
    for i,(code,t,s) in enumerate(zip(map(int,codes),map(int,y),static)):
        if i%128==0 and not carry:
            counts.clear()
            totals.clear()
        p=np.full((6,len(ds)),s)
        for k in range(2,min(i%128+1,8)+1):
            radix=1<<(7*k)
            row=radix+(code&(radix-1))
            key=(row<<7)|t
            old=counts.get(key,0)
            total=totals.get(row,0)
            if total:
                p[:k-1]=(old+ds*p[:k-1])/(total+ds)
            counts[key]=old+1
            totals[row]=total+1
        mat[i,1:]=.9*p.ravel()+.1*s
        peak=max(peak,len(counts))
    return mat,peak

def report(ns,base,tabs,d,z):
    p=frozen(ns,base,tabs,d,z)
    loss=-np.log2(p)
    r=dict(bpc=float(loss.mean()),chunks=[round(float(t.mean()),6) for t in np.array_split(loss,15)])
    for carry in (False,True):
        a=now()
        probs,peak=promote(*z,p,carry)
        assert np.isfinite(probs).all() and probs.min()>0 and probs.max()<=1.00000000001
        blocks=1 if carry else len(p)//128
        l=np.concatenate([mixture(b)[0] for b in np.split(probs,blocks)])
        r["carry" if carry else "reset"]=dict(bpc=float(l.mean()),peak_pairs=peak,
            chunks=[round(float(t.mean()),6) for t in np.array_split(l,15)],seconds=now()-a)
    return r

def main(path=None):
    ns=run(path)
    x,v=ns['corpus']()
    f=ns['make_coder']()
    t=now()
    data=[]
    for i,part in enumerate(x):
        n=len(part)-1 if i==0 else (len(part)-1)//128*128
        addr,_=ns['through'](f,part[:n])
        data.append((addr,part[1:n+1].astype(np.uint64)))
    s=now()
    (val,k,d),packed,_=fit(ns,data[:2],v)
    prior,tables=restore(packed)
    b=now()
    (bpc,pruned,rule,level),options=prune(ns,prior,tables,d,data[1])
    result=dict(hash=ns["HASH"],encode_s=s-t,full_fit_s=b-s,prune_fit_s=now()-b,
                validation=bpc,bytes=len(pruned),sha=hashlib.sha256(pruned).hexdigest(),
                rule=rule,level=level,options=options,depth=k,discount=d)
    result["full"]=report(ns,prior,tables,d,data[2])
    result["pruned"]=report(ns,*restore(pruned),d,data[2])
    return result

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),allow_nan=False,indent=2))
