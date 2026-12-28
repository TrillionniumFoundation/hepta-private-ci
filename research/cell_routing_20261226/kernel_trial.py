"""Frozen development grid, block removal checks and source-clustered evaluation."""
from fractions import Fraction
from itertools import permutations
from math import comb
from statistics import median
from time import perf_counter_ns as clock
import sys
import numpy as np

from cell_kernel import Blocks,fit,normalize,residual,select
from massive_cell import demonstrations,respond
from massive_data import N,ROOT,dataset
from massive_guard import fourth,gate,support
from massive_match import calibration,third
from massive_match_fit import once,scoring
from massive_panel import LANG,body,digest,require
from massive_prior import external

ARMS=("prior","ridge","add","bp","kernel","linear")
GROUPS={"seen":slice(0,4),"new":slice(4,10)}


def build(row,z,y,p,choice):
    if row=="prior":
        return p,None
    if row in ("kernel","linear"):
        return fit(z,y,p,choice["full" if row=="kernel" else row]["params"])
    key={"ridge":"R","add":"A","bp":"B"}[row]
    return once(key,[64,16 if key=="B" else 2],z,y,p)


def score(model,x):
    return scoring(model,x) if isinstance(model,tuple) else model.scores(x)


def withdraw(data,demo,dev,choice,owner):
    settings=choice["full"]["params"]
    rows,y=demo.admit(15,7)
    groups=[np.flatnonzero(demo.peers[rows]==bit) for bit in (1,2,4,8)]
    states=[(15,7)]+[(15^bit,7) for bit in (1,2,4,8)]+[(15,7^bit) for bit in (1,2,4)]
    records=[]
    for peers,sources in states:
        keep,labels=demo.admit(peers,sources)
        ref=fit(data.x[keep],labels,data.p,settings).scores(dev)
        raw=respond(dev@data.p,owner)
        live=support(labels)
        want=gate(raw,respond(ref,owner),live)
        err=inv=0.
        for order in permutations(range(4)):
            table=Blocks(data.x[:N],data.p,settings)
            for v in order:
                table.append(rows[groups[v]],y[groups[v]])
            table.remove(np.setdiff1d(rows,keep))
            by_id=np.argsort(table.ids)
            require(np.array_equal(table.ids[by_id],keep) and
                    np.array_equal(table.labels[by_id],labels),"post withdrawal membership")
            inv=max(inv,table.validate())
            test=table.head().scores(dev)
            err=max(err,float(np.max(abs(test-ref))))
            require(np.array_equal(gate(raw,respond(test,owner),live),want),"post withdrawal action")
        require(err<1e-8,"score agreement")
        records.append(dict(peers=peers,sources=sources,size=len(keep),support=int(live.sum()),
                            inverse=inv,scores=err,actions=digest(want.tolist())))
    return dict(sizes=[len(v) for v in groups],orders=24,states=records)


def sign_tail(w,l):
    n=w+l
    return Fraction(sum(comb(n,i) for i in range(w,n+1)),2**n)


def compare(y,guess,mask):
    require(len(y)%10==0 and mask.shape==y.shape,"translations")
    hits={k:((g==y)&mask).reshape(-1,10).astype(int) for k,g in guess.items()}
    summary={}
    for name,part in GROUPS.items():
        totals={k:int(x[:,part].sum()) for k,x in hits.items()}
        effect={}
        for k,x in hits.items():
            diff=(hits["kernel"][:,part]-x[:,part]).sum(axis=1)
            w,l=int((diff>0).sum()),int((diff<0).sum())
            tail=sign_tail(w,l)
            effect[k]=dict(w=w,l=l,ties=int((diff==0).sum()),gain=int(diff.sum()),
                           sign_tail=str(tail),at_025=tail<=Fraction(1,40))
        summary[name]=dict(count=int(mask.reshape(-1,10)[:,part].sum()),correct=totals,effect=effect)
    passed=all(g["effect"][a]["gain"]>=0 for g in summary.values() for a in ("ridge","bp"))
    better=any(g["effect"]["bp"]["gain"]>0 for g in summary.values())
    evidence=all(g["effect"]["bp"]["at_025"] for g in summary.values())
    return dict(groups=summary,languages={k:x.sum(axis=0).tolist() for k,x in hits.items()},
                counts=mask.reshape(-1,10).sum(axis=0).tolist(),quality=passed and better,both_tails=evidence)


def panel(d,heads,live,owner):
    x=d.examples
    raw=respond(score(heads["prior"],x),owner)
    actions={a:gate(raw,respond(score(model,x),owner),live) for a,model in heads.items()}
    for pred in actions.values():
        require(np.array_equal((pred==d.y)[~live[d.y]],(raw==d.y)[~live[d.y]]),"unsupported changed")
    return dict(sources=len(d.y)//10,input=digest(d.description),pred=digest({k:v.tolist() for k,v in actions.items()}),
                all=compare(d.y,actions,np.ones_like(d.y,dtype=bool)),clean=compare(d.y,actions,~d.earlier))


def setup():
    task,bank=dataset()
    data=external(task)
    demo=demonstrations(task,bank)["center"]
    z,y,p,dev,truth,owner=calibration(task,data,demo)
    choice=select(z,y,p,dev,truth,owner)
    heads={k:build(k,z,y,p,choice) for k in ARMS}
    raw=respond(dev@p,owner)
    live=support(y)
    scores={k:(gate(raw,respond(score(h,dev),owner),live)==truth).reshape(-1,4).sum(axis=0).tolist()
            for k,h in heads.items()}
    require(choice["full"]["languages"]==scores["kernel"] and
            choice["linear"]["languages"]==scores["linear"],"search replay")
    return task,data,demo,choice,heads,live,scores,(z,y,p,dev,truth,owner)


def calibration_report():
    task,data,demo,choice,heads,live,hits,args=setup()
    history={name:panel(d,heads,live,task.owner) for name,d in
             (("v",data),("t",third(task)),("f",fourth(task)))}
    checks=withdraw(data,demo,args[3],choice,task.owner)
    return dict(settings=choice,development=hits,withdrawals=checks,descriptive=history,languages=LANG)


def bench():
    _,_,_,choice,heads,_,_,args=setup()
    z,y,p,dev,truth,owner=args
    expected={a:score(heads[a],dev) for a in ARMS}
    start=clock()
    repeat=select(*args)
    search=clock()-start
    require(repeat==choice,"selection")
    times={a:[] for a in ARMS}
    for i in range(31):
        j=i%len(ARMS)
        for a in ARMS[j:]+ARMS[:j]:
            t=clock()
            h=build(a,z,y,p,choice)
            b=clock()
            out=score(h,dev)
            e=clock()
            require(np.array_equal(out,expected[a]),"unstable predictions")
            times[a].append([b-t,e-b,e-t])
    med={a:list(map(median,zip(*v,strict=True))) for a,v in times.items()}
    return dict(loops=31,version=np.__version__,search_ns=search,medians_ns=med,
                samples_ns=times,faster=all(med["kernel"][j]<med["bp"][j] for j in (0,2)))


if __name__=="__main__":
    if len(sys.argv)==1:
        report=calibration_report()
    elif sys.argv[1:]==["bench"]:
        report=bench()
    else:
        raise SystemExit("usage: kernel_trial.py [bench]")
    sys.stdout.buffer.write(body(report)+b"\n")
