"""Revalue shared integer controls with the original conditional estimator, including mixed laws."""
import os
import time
from pathlib import Path
from mixture import (VARIANTS,Mix,BASE)
from mixture import (np,torch,DESIGN,floor,DEN,Book,Law,codebook,check_sources,digest,dump,
                     price,initialize,Pairs,read,require,utility,weights)
from tree_exit_eval import samples,NAMES,panel_for,individual
from tree_policy_eval import lookup
from fluid_eval import measure
from two_eval import convert


def probe(mix,cap,variant,ref,random):
    group,n=mix.g,mix.count
    y,e=mix.score(cap)
    f,m,h=mix.certify(y,e)
    value=floor(f,m,h,variant)
    require(abs(value-ref)<2.e-12,"frozen lower bound")
    stops=[np.zeros(k,bool) for k in mix.l.tree.width[:3]]
    def root(a,w):
        return utility(price(mix.l,a,stops,w),BASE)
    delta=(utility(y,BASE)-utility(mix.y,BASE)).mean(1)
    quality=(mix.e-e).mean(1)/8.
    slack=[]
    error=0.
    for r in random:
        w=r[group]/n[group]
        surplus=float(root(y,w)-root(mix.y,w)-r@m)
        error=max(error,float(np.max(abs(r@h-w@quality))),abs(r@f-w@delta))
        slack.append(surplus)
    require(min(slack)>=-2.e-12 and error<2.e-12,"empirical mixture")
    return dict(minimum=value,checked=len(random),slack=min(slack),gap=float(error),
                constant=float(f.min()),recursive=float(m.min()),loss_min=h.min(0).tolist(),
                average=h.mean(0).tolist())


def revalue(net,base,rows,persons,frozen,key,reference,variants=VARIANTS):
    panel=panel_for(base,rows)
    law=Law(panel.tree)
    book=Book(net,panel,law)
    ids,missing=lookup(frozen["codes"],codebook(panel))
    require(not any(missing),"observed signals")
    cuts=np.r_[0,np.cumsum(frozen["dates"][:3])]
    w,individuals=weights(persons)
    g=np.unique(persons,return_inverse=True)[1]
    count=np.bincount(g)
    if key=="train":
        rng=np.random.default_rng(97267)
        random=np.vstack([np.eye(len(count)),np.full((1,len(count)),1./len(count)),
            *(rng.dirichlet(np.full(len(count),k),size=16) for k in (.05,.5,5.))])
    policies=["on",*variants]
    people={k:np.zeros((len(count),6)) for k in policies}
    records=[]
    gap=0.
    for i,item in enumerate(frozen["reports"]):
        p=Pairs(book,i)
        mix=Mix(p,g) if key=="train" else None
        model={}
        for k in policies:
            if k=="on":
                cap=book.on[i]
            else:
                a=convert(item[k]["settled"],ids,cuts)
                j,cap=p.settle(a/DEN)
                require(np.array_equal(j,a),"canonical integer controls")
            s,h=measure(p,cap,w,individuals)
            _,e,_,_=book.rewards(cap[None])
            people[k]+=np.column_stack((h,np.asarray(individuals)@e[0].mean(1)))/len(DESIGN)
            if k=="on":
                old=reference["models"][i][k]
                for name,u in s.items():
                    gap=max(gap,float(np.max(abs(np.asarray(u)-old[name]))))
            require(abs(s["fee"]-reference["models"][i]["on"]["fee"])<1.e-12,"fees")
            model[k]=s
            if mix and k!="on":
                s["test"]=probe(mix,cap,k,item[k]["minimum"],random)
        records.append(model)
    require(gap<2.e-12,"comparison arm")
    names=("recursive","constant","text","image","audio","video")
    # Positive quality changes always correspond to reductions in cost.
    d={k:(people[k]-people["on"])*[1.,1.,-1.,-1.,-1.,-1.] for k in variants}
    out={name:individual({k:v[:,i] for k,v in d.items()}) for i,name in enumerate(names)}
    return dict(n=len(rows),groups=len(count),missing=[len(k) for k in missing],gap=gap,models=records,people=out)


@torch.no_grad()
def evaluate(root,prefix="mixture",variants=VARIANTS,extra=()):
    start=time.monotonic()
    out=Path(prefix+"-evaluation.json")
    require(not out.exists(),"new output")
    files=(prefix+"-training.json","mixture_eval.py","mixture.py","two-evaluation.json","two_eval.py",
           "tree_exit_eval.py","tree_exit.py","fluid_eval.py","tree_policy_eval.py","MIXTURE.md",*extra)
    hashes={f:digest(f) for f in files}
    fit=read(files[0])
    ref=read("two-evaluation.json")
    for d in (fit,ref):
        check_sources(d)
    net,train,_=initialize(False)
    require(fit["codes"]==codebook(train) and fit["denominator"]==DEN,"book")
    data=samples(root)
    panels={}
    for key in NAMES:
        panels[key]=r=revalue(net,data["train"][0],*data[key],fit,key,ref["panels"][key],variants)
        print(key,r["gap"],time.monotonic()-start,flush=True)
    require(all(digest(k)==v for k,v in hashes.items()),"untouched")
    dump(out,dict(sources=hashes,panels=panels,seconds=time.monotonic()-start))


if __name__=="__main__":
    evaluate(Path(os.environ["GRID_ROOT"]))
