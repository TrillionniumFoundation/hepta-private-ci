"""Select only on development, evaluate the same guarded arms on both frozen tasks."""
from fractions import Fraction
from itertools import product
from math import comb
from statistics import median
from time import perf_counter_ns
import sys
import numpy as np

from massive_panel import body,digest,require
from menu_direct import ARMS,collect,fit,head,select
from menu_inputs import A,B,first,second,second_test,sixth


def development(task):
    train=task.examples()
    require(len(train[1])==task.meta["total"],"support")
    result=select(*train,task.dev,task.truth)
    heads={k:fit(k,*train,result["params"]) for k in ARMS}
    labels={}
    for key,model in heads.items():
        pred,z=model.act(task.dev)
        labels[key]=dict(hits=int((pred==task.truth).sum()),actions=digest(pred.tolist()))
    require(labels["direct"]["hits"]==result["prior"]+result["gain"],"rebuild")
    return dict(search=result,dev=labels,support=task.meta),heads


def surgery(task,params,inputs):
    parts={}
    k=task.p.shape[1]
    for peer,sources in product((1,2,4,8),range(1,8)):
        take=(task.peers==peer)&(task.sources==sources)
        if take.any():
            parts[peer,sources]=collect(task.x[take],task.y[take],k)
    empty=collect(task.x[:0],task.y[:0],k)
    all_parts=empty
    for part in parts.values():
        all_parts=all_parts.combine(part)
    stamps=[]
    for mask,retained in product(range(16),range(8)):
        state=empty
        cut=all_parts
        for (peer,sources),part in parts.items():
            if peer&mask and sources&retained:
                state=state.combine(part)
            else:
                cut=cut.combine(part,-1)
        keep=((task.peers&mask)!=0)&((task.sources&retained)!=0)
        base=fit("direct",task.x[keep],task.y[keep],task.p,params)
        result=base.act(inputs)[0]
        for total in (state,cut):
            candidate=head(task.p,total,params)
            require(np.array_equal(candidate.counts,base.counts) and
                    np.max(abs(candidate.w-base.w))<1.e-10 and
                    np.array_equal(candidate.act(inputs)[0],result),"withdrawal equivalence")
        stamps.append([mask,retained,int(keep.sum()),digest(result.tolist())])
    return dict(buckets=len(parts),states=len(stamps),digest=digest(stamps),requests=len(inputs))


def compare(direct,control):
    require(direct.shape==control.shape and direct.ndim==2 and direct.dtype==control.dtype==bool,
            "paired outcomes")
    delta=direct.astype(int).sum(axis=1)-control.sum(axis=1)
    w=int((delta>0).sum())
    l=int((delta<0).sum())
    n=w+l
    tail=Fraction(sum(comb(n,j) for j in range(w,n+1)),1<<n)
    return dict(gain=int(delta.sum()),wins=w,losses=l,ties=len(delta)-n,
                rescued=int((direct&~control).sum()),lost=int((control&~direct).sum()),
                tail=str(tail),meets=tail<=Fraction(1,60))


def group(pred,y,mask):
    require(mask.ndim==2 and mask.size==len(y),"clusters")
    hits={k:(a==y).reshape(mask.shape)&mask for k,a in pred.items()}
    effects={k:compare(hits["direct"],h) for k,h in hits.items() if k!="direct"}
    return dict(requests=int(mask.sum()),hits={k:int(h.sum()) for k,h in hits.items()},
                effects=effects,noninferior_counts=all(row["gain"]>=0 for row in effects.values()))


def report_a(models):
    x,y,clean=sixth()
    pred={k:m.act(x)[0] for k,m in models.items()}
    result={}
    for name,part in (("seen",slice(0,4)),("new",slice(4,None))):
        mask=np.zeros((290,10),bool)
        mask[:,part]=True
        result[name]=group(pred,y,mask)
        result[name+"_clean"]=group(pred,y,mask&clean.reshape(mask.shape))
    result["languages"]={k:(v==y).reshape(-1,10).sum(axis=0).tolist() for k,v in pred.items()}
    result["actions"]={k:digest(v.tolist()) for k,v in pred.items()}
    return result


def report_b(task,models):
    x,y,clean,owners,domains=second_test()
    pred={}
    abstention={}
    for k,m in models.items():
        a,z=m.act(x)
        pred[k]=a[:len(y)]
        cutoff=float(np.sort(m.act(task.dev)[1])[300])
        accepted=z>=cutoff
        abstention[k]=dict(in_scope=int(accepted[:len(y)].sum()),
                           correct=int(((pred[k]==y)&accepted[:len(y)]).sum()),
                           out_of_scope=int(accepted[len(y):].sum()),
                           oos_total=len(x)-len(y),development_item=301)
    domain={k:[int(((owners[y]==i)&(v==y)).sum()) for i in range(10)] for k,v in pred.items()}
    return dict(test=group(pred,y,np.ones((len(y),1),bool)),clean=group(pred,y,clean[:,None]),
                domains=domains,hits_by_domain=domain,abstention=abstention,
                actions={k:digest(v.tolist()) for k,v in pred.items()})


def outcome(a,b):
    sets=[a["seen"],a["new"],b["test"]]
    rows=[p["effects"]["bp"] for p in sets]
    pass_all=(all(p["noninferior_counts"] for p in sets) and
              max(rows[0]["gain"],rows[1]["gain"])>0 and rows[2]["gain"]>0)
    return dict(quality=pass_all,sign_support=all(e["meets"] for e in rows))


def bench(task):
    train=task.examples()
    begin=perf_counter_ns()
    selected=select(*train,task.dev,task.truth)
    elapsed=perf_counter_ns()-begin
    methods=ARMS[1:]
    results={k:[] for k in methods}
    for i in range(-3,31):
        j=i%len(methods)
        for key in methods[j:]+methods[:j]:
            before=perf_counter_ns()
            model=fit(key,*train,selected["params"])
            start=perf_counter_ns()
            pred,z=model.act(task.dev)
            end=perf_counter_ns()
            require(np.isfinite(z).all() and pred.shape==task.truth.shape,"benchmark")
            if i>=0:
                results[key].append([start-before,end-start,end-before])
    med={k:list(map(median,zip(*rows))) for k,rows in results.items()}
    return dict(ns=results,medians=med,selection_ns=elapsed,params=selected["params"],
                faster=all(med["direct"][j]<med["bp"][j] for j in (0,2)))


def study(pins):
    a,b=first(),second(pins)
    dev_a,ma=development(a)
    dev_b,mb=development(b)
    checks={task.name:surgery(task,d["search"]["params"],task.dev) for task,d in ((a,dev_a),(b,dev_b))}
    pa=report_a(ma)
    pb=report_b(b,mb)
    return dict(a=A,b=B,observations=pins,development=[dev_a,dev_b],checks=checks,
                massive=pa,clinc=pb,decision=outcome(pa,pb))


if __name__=="__main__":
    require(len(sys.argv)==5,"mode and three observation identities")
    pins=dict(zip("sqm",sys.argv[2:],strict=True))
    if sys.argv[1]=="bench":
        d={m.name:bench(m) for m in (first(),second(pins))}
    else:
        require(sys.argv[1]=="study","mode")
        d=study(pins)
    sys.stdout.buffer.write(body(d)+b"\n")
