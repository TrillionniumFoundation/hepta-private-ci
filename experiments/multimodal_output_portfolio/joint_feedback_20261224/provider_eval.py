"""Reconstruct integer holdings and two provider assignments under the same measured histories."""
from pathlib import Path
import sys
import time
import os
from hashlib import sha256

from provider import (np,torch,INDEX,NAMES,DESIGN,Book,Purchase,initialize,Law,check_sources,read,
                      require,digest,dump,BASE,der,utility,peer,DEN,codes,Mix)
from tree_exit_eval import panel_for,individual,samples,weights,NAMES as GROUPS
from tree_exit import price
from tree_policy_eval import lookup
from two_eval import convert
from word_native import Native,ledger
from native_allot import probes,Receipts
from fluid import inverse


def exposure(part,l):
    activity=(part[l.leaf]>0).any(2)
    # To produce a later peer output its previous dynamics must be replayed.
    causal=np.maximum.accumulate(activity*np.arange(1,5),axis=1)
    return causal,activity.cumsum(1)


def cost_bound(mix,cap,part,y,e):
    fixed,moving,h=mix.certify(y,e)
    l=mix.l
    calls,_=exposure(part,l)
    v=(1.+mix.brow)*calls
    # Extreme ratios of parental and child utility derivatives on (-infinity,1].
    for t,g in enumerate(l.tree.raw):
        a=mix.parent[t]
        b=mix.beta[t]
        slope=np.maximum((1.+a)/(1.+b),der(1.,a)/der(1.,b))
        v[:,t:]*=slope[g,None]
    cf=mix.average(calls.mean(1))*(1.+BASE)
    cm=mix.average(v.mean(1))
    def threshold(a,q):
        if a.min()<-1.e-12:
            return 0.
        ix=q>0.
        return max(0.,float((a[ix]/q[ix]).min())) if ix.any() else None
    return dict(constant=threshold(fixed,cf),recursive=threshold(moving,cm),
                minimum=float(min(fixed.min(),moving.min(),h.min())),quality=h.min(0).tolist(),
                max_charge=[float(cf.max()),float(cm.max())])


def translated(record,market,ids,cuts):
    p=market.p
    words=convert(record["words"],ids[:3],cuts[:4])
    z,cap=p.settle(words/DEN)
    require(np.array_equal(z,words),"bounded word")
    index=np.concatenate([cuts[i]+np.array(col) for i,col in enumerate(ids)])
    table=np.asarray(record["purchase"],np.int64)[index]
    part=table[market.at]
    if record["rates"] is not None:
        require(np.array_equal(cap,market.on) and np.array_equal(
            part,(cap*np.asarray(record["rates"]))//DEN),"time-invariant share")
    return words,cap,part


def metrics(a,cap,part,w,people,mix):
    l=a.p.l
    y,e=a.audit(cap,part)
    stop=[np.zeros(n,bool) for n in l.tree.width[:3]]
    def score(y,p):
        return price(l,y,stop,p),float(inverse(p@utility(y,BASE).mean(1),BASE))
    v=score(y,w)
    calls,live=exposure(part,l)
    wc=w[:,None]
    received=(part[l.leaf]/a.book.ord).cumsum(1)
    per=np.column_stack((np.array([score(y,p) for p in people]),np.array(people)@e.mean(1)))
    result=dict(recursive=v[0],constant=v[1],mean=float(w@y.mean(1)),costs=(w@e.mean(1)).tolist(),
        fee=float(w@a.p.fee.mean(1)),partner=(w@received.mean(1)).tolist(),
        calls=float(w@calls.mean(1)),active=float(w@live.mean(1)),
        share=float(w@((part[l.leaf].sum(2)).cumsum(1)/np.maximum(1,cap[l.leaf].sum(2).cumsum(1))).mean(1)))
    if mix:
        result["bound"]=cost_bound(mix,cap,part,y,e)
    return result,per,y,calls


def additional(l,y,calls,w,benchmark):
    stops=[np.zeros(n,bool) for n in l.tree.width[:3]]
    def scores(c):
        q=y-c*calls
        return price(l,q,stops,w),float(inverse(w@utility(q,BASE).mean(1),BASE))
    if not calls.any():
        return None
    def bound(i):
        a,b=0.,1.
        if scores(0.)[i]<=benchmark[i]:
            return 0.
        while scores(b)[i]>benchmark[i] and b<1.e3:
            b*=2.
        require(scores(b)[i]<=benchmark[i],"bracket")
        for _ in range(34):
            t=(a+b)/2.
            if scores(t)[i]>=benchmark[i]:
                a=t
            else:
                b=t
        return a
    return [bound(0),bound(1)]


def test(net,train,data,key,fit,prior,native,receipt):
    panel=panel_for(train,data[0])
    law=Law(panel.tree)
    book=Book(net,panel,law)
    ids,lost=lookup(fit["codes"],codes(panel))
    require(not any(lost),"covered")
    cuts=np.r_[0,np.cumsum(fit["dates"])]
    w,people=weights(data[1])
    group=np.unique(data[1],return_inverse=True)[1]
    rows=[]
    subsets={"all":INDEX,**{t:[i for i in INDEX if DESIGN[i][1]==t]for t in ("leak","paired")},
             **{t:[i for i in INDEX if DESIGN[i][2]==t]for t in ("constant","recursive")}}
    individuals={tag:{k:np.zeros((len(people),6))for k in NAMES} for tag in subsets}
    start=receipt.positive
    error=0.
    for i,entry in zip(INDEX,fit["reports"],strict=True):
        require(entry["parent"]==i and entry["partner"]==peer(i),"matched")
        a=Purchase(book,i)
        mix=Mix(a.p,group) if key=="train" else None
        row={}
        for name in NAMES:
            src=entry["choices"][name]
            words,cap,part=translated(src,a,ids,cuts)
            ledger(native,a.p,words,cap)
            receipt.replay(law,cap,part)
            result,h,y,calls=metrics(a,cap,part,w,people,mix)
            row[name]=result
            for tag,subset in subsets.items():
                if i in subset:
                    individuals[tag][name]+=h/len(subset)
            if name in ("parent","single"):
                older=prior["models"][i]["on" if name=="parent" else "everyone"]
                for f in ("recursive","constant","mean","costs","fee"):
                    error=max(error,float(np.max(abs(np.asarray(older[f])-result[f]))))
            if mix:
                error=max(error,abs(result["bound"]["minimum"]-src["minimum"]))
            if name=="joint":
                for against in ("parent","single"):
                    base=row[against]
                    result["break_even_"+against]=additional(law,y,calls,w,[base["recursive"],base["constant"]])
        rows.append(row)
    require(error<2.e-12,"revaluation")
    summary={}
    contrasts=[("joint",k) for k in NAMES[:-1]]+[("constant","parent"),("single","parent")]
    for tag,batch in individuals.items():
        diffs={k+"-"+b:(batch[k]-batch[b])*[1.,1.,-1.,-1.,-1.,-1.] for k,b in contrasts}
        summary[tag]={t:individual({k:v[:,j]for k,v in diffs.items()})
                      for j,t in enumerate(("recursive","constant","text","image","audio","video"))}
    return dict(n=law.n,groups=len(people),nodes=law.tree.width,error=error,models=rows,individual=summary,
                receipts=receipt.positive-start)


@torch.no_grad()
def run(root,paths):
    start=time.monotonic()
    out=Path("provider-evaluation.json")
    require(not out.exists(),"new")
    files=("provider-training.json","level-evaluation.json","provider_eval.py","provider.py",
           "native_allot.py","word_native.py","allot-build.json","allot.hia","allot.py","tree_exit.py",
           "tree_exit_eval.py","two_eval.py","mixture.py","shrink-build.json","prorate-build.json",
           "debit-build.json","quarter-build.json","tree_safe_eval.py","tree_policy_eval.py")
    hashes={k:digest(k)for k in files}
    fit,old=[read(k) for k in files[:2]]
    for r in (fit,old):
        check_sources(r)
    images=[read(k+"-build.json")["shared"] for k in ("allot","shrink","prorate","debit","quarter")]
    require([digest(k) for k in paths]==images,"images")
    receipt=Receipts(paths[0])
    checks=probes(receipt.fn)
    native=Native(paths[1:])
    net,train,_=initialize(False)
    require(codes(train)==fit["codes"] and fit["denominator"]==DEN,"tree")
    data=samples(root)
    panels={}
    for name in GROUPS:
        panels[name]=r=test(net,data["train"][0],data[name],name,fit,old["panels"][name],native,receipt)
        print(name,r["receipts"],r["error"],time.monotonic()-start,flush=True)
    require(native.calls["products"]==receipt.positive==receipt.negative and
            all(digest(k)==v for k,v in hashes.items()),"files and calls")
    dump(out,dict(sources=hashes,images=images,panels=panels,seconds=time.monotonic()-start,
                  probes=checks,receipts=receipt.positive,refusals=receipt.negative,calls=dict(native.calls)))


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]),[Path(k) for k in sys.argv[1:]])
