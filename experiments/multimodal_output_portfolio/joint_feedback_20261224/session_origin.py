"""Ordered, label-free rolling odds for recurrent use of a sensor."""
from pathlib import Path
import numpy as np
from scipy.special import expit
from origin_gate import (Mixture,levels,prior,Arms,GRID,tick,require,U,V,PRICES,Market)
from origin_population import population,take,sample,read,weights
from tree_policy import check_sources,digest,dump

LABELS=("old","local","posterior","one","four","sixteen","sixtyfour","vote","prior","reset4","reset16",
        "off","old_paid","local_paid","sixteen_paid")
STAGES=("cold","short","full")


def online(logits):
    # No labels, timestamps or archive metadata in either the input or state.
    history=[]
    records=[]
    for i,z in enumerate(logits):
        before=float(sum(history[-16:]))
        history.append(float(np.clip(z,-8.,8.)))
        q=[sum(history[-n:])for n in (1,4,16,64)]
        hard=sum(x>0 for x in history[-16:])
        mark=.5+.5*np.sign(2*hard-len(history[-16:]))
        reset=[sum(history[-(i%n+1):])for n in (4,16)]
        records.append([0.,1.,expit(z),*expit(q),mark,expit(before),*expit(reset)])
        history=history[-64:]
    return tick(np.array(records).T)


def route(d,gate,streams):
    z=gate.design(d.rows.x)@gate.coeff
    out=np.zeros((11,len(z)))
    age=np.zeros(len(z),int)
    for idx in streams:
        a=z[idx]
        x=online(a)
        for t in (1,4,15,16,64):
            if len(a)>t:
                other=a.copy()
                other[t:]=50.-a[t:]
                require(np.array_equal(online(other)[:,:t],x[:,:t]),"future context")
        out[:,idx]=x
        age[idx]=np.arange(1,len(idx)+1)
    require(np.array_equal(np.sort(np.concatenate(streams)),np.arange(len(z))) and age.min()==1,"one stream")
    return out,age


def prepare(d,gate,nets,solutions,streams):
    out,age=route(d,gate,streams)
    init=levels(d,nets)
    fit=gate.enc.predict(d.rows.x)
    bundle=[]
    for j,(v,c) in enumerate(zip(init,solutions["models"],strict=True)):
        par=GRID[c["recursive"]]
        a,b=d.book[j]
        plain=Arms(d,v,fit,a,par).quality(out)
        off=Arms(d,v,fit,a,par,True).quality(out[5:6])
        paid=Arms(d,v,fit,b,par).quality(out[[0,1,5]])
        bundle.append((np.concatenate((plain,off)),paid,a.pay,a.send))
    return bundle,out,age


def price(d,solution,ix,w,local):
    bundle,out,age=solution
    market=Market(d.rows.features[ix],w)
    rows=[]
    for a,b,buy,use in bundle:
        vals=market.value(a[:,ix])
        options=[]
        for n,pos in enumerate((0,1,5)):
            fees=[]
            for j,fee in enumerate(PRICES):
                sent=use[ix,j]
                entered=buy[ix,j]
                y=np.where(sent[:,None],b[n,ix],a[pos,ix])
                y[:,2:]-=entered[:,None]*(fee/256.)
                fees.append(market.scalar(y,entered))
            options.append(float(V(np.mean(U(np.asarray(fees),.45)),.45)))
        rows.append(np.r_[vals,options])
    stages=[]
    for mask in (age==1,(age>=2)&(age<16),age>=16):
        subset=mask[ix]
        loc=ix[subset]
        require(len(loc)>0,"length stratum")
        h=Market(d.rows.features[loc],w[subset]/w[subset].sum())
        k=np.stack([h.value(a[[int(local),5]][:,loc])for a,*_ in bundle])
        wrong=abs(float(out[5,loc]@h.w)-float(local))
        stages.append([wrong,float(np.mean(k[:,1]-k[:,0]))])
    return np.stack(rows),out[:,ix]@w,np.array(stages)


def mean(items):
    return tuple(np.mean(term,axis=0) for term in zip(*items,strict=True))


def report(panel,samples):
    central,share,stages=panel
    ix=LABELS.index("sixteen")
    delta=np.array([(x[0][:,ix,None]-x[0]).mean(0) for x in samples])
    return dict(values=central.tolist(),weights=share.tolist(),stages=stages.tolist(),n=len(samples),
        average=delta.mean(0).tolist(),worst=delta.min(0).tolist(),best=delta.max(0).tolist(),
        wins=(delta>1.e-12).sum(0).tolist(),losses=(delta< -1.e-12).sum(0).tolist())


def run():
    files=("SESSION_ORIGIN.md","session_origin.py","origin_gate.py","origin_population.py",
           "conditional-origin.json","origin-gates.json","origin-gate-transfer.json")
    refs={k:digest(k) for k in files}
    settings=read("conditional-origin.json")
    locked=read("origin-gates.json")
    history=read("origin-gate-transfer.json")
    for src in (settings,locked,history):
        check_sources(src)
    nets=prior()
    a,w,b,part,dev=population()
    panels={}
    groups=[None]*26
    for k,fit in enumerate(settings["folds"]):
        tr,s=sample(part,[j for j in range(26) if j%5!=k])
        gate=Mixture(a,w,take(b,tr),s)
        require(gate.info==locked["selections"][k]["classifier"],"same fit")
        if k==5:
            break
        kept=[j for j in range(26) if j%5==k]
        ix,_=sample(part,kept)
        require(len(np.intersect1d(ix,tr))==0,"fold")
        rank=np.full(len(b.rows.x),-1)
        rank[ix]=np.arange(len(ix))
        d=take(b,ix)
        solution=prepare(d,gate,nets,fit,[rank[v]for j in kept for speaker in part[j]for v in speaker])
        for j in kept:
            groups[j]=mean([price(d,solution,rank[v],np.full(len(v),1./len(v)),True)
                            for speaker in part[j]for v in speaker])
        print("fold",k,flush=True)
    panels["lists"]=report(mean(groups),groups)
    for key,(d,persons) in dev.items():
        mass,each=weights(persons)
        people=[np.flatnonzero(v)for v in each]
        solution=prepare(d,gate,nets,fit,people)
        pooled=price(d,solution,np.arange(len(persons)),mass,False)
        samples=[price(d,solution,idx,h[idx],False)for idx,h in zip(people,each,strict=True)]
        panels[key]=report(pooled,samples)
    gap=0.
    for key,p in panels.items():
        prev=np.array(history["panels"][key]["means"])
        v=np.array(p["values"])
        gap=max(gap,float(abs(v[:,[0,1,2,12,13]]-prev[:,[0,1,3,10,11]]).max()))
        print(key,np.round(v.mean(0),6),np.round(p["stages"],6),flush=True)
    require(gap<2.e-10 and all(digest(k)==v for k,v in refs.items()),"anchors")
    dest=Path("session-origin.json")
    require(not dest.exists(),"fresh")
    dump(dest,dict(panels=panels,labels=LABELS,sources=refs,gap=gap,stages=STAGES,used_dev=True))


if __name__=="__main__":
    run()
