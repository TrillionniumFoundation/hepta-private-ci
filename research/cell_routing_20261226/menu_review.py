"""Post-study checks on the two frozen selections. No test-driven parameter choice."""
from collections import Counter,defaultdict
from statistics import median
import sys

import numpy as np

from cell_kernel import normalize
from massive_data import ROOT,checked
from massive_panel import body,digest,require
from menu_direct import ARMS,decision,fit,winner
from menu_inputs import first,second,second_test,sixth

RESULT="04e673cd20bb9e525e9757c72ba1ba87f7c1312e39f6b9f3e15c6f7457bc4412"
TIMES="2f86975623439cad4760c8c8a6e08297915ab94b3cd00ccff159fcb28cfdfb8b"


def dual(task,params):
    # (U^T U + I)^-1 U^T = U^T (U U^T + I)^-1. Compare to the full primal code.
    x,y,p=task.examples()
    u=normalize(x)
    n=np.bincount(y,minlength=p.shape[1])
    Y=np.eye(p.shape[1])[y]
    c=(u.T@Y)/(n+1)
    h=u.T@np.linalg.solve(u@u.T+np.eye(len(y)),Y)
    w=params[0]*(c*(1-params[1])+h*params[1])
    direct=fit("direct",x,y,p,params)
    require(np.array_equal(n,direct.counts) and np.max(abs(w-direct.w))<1e-10,"primal vs dual")
    return c,h,n


def reversal(q,x,y,chosen,test_sets):
    c,h,n=dual(q,chosen["search"]["params"])
    params=chosen["search"]["params"]
    train=q.examples()
    heads={key:fit(key,*train,params) for key in ARMS}
    def segment(v,target,reference=None):
        base=v@q.p
        p=winner(base)
        pred={key:arm.act(v)[0] for key,arm in heads.items()}
        d,b=pred["direct"],pred["bp"]
        if reference is not None:
            require(all(digest(a.tolist())==reference[k] for k,a in pred.items()),"frozen actions")
        else:
            require(all(digest(a.tolist())==chosen["dev"][k]["actions"] for k,a in pred.items()),"dev actions")
        branches={}
        for label,mask in (("both_stay",(b==p)&(d==p)),("same_change",(b!=p)&(d==b)),
                 ("direct_only",(d!=p)&(b==p)),("bp_only",(d==p)&(b!=p)),
                 ("different_changes",(d!=b)&(d!=p)&(b!=p))):
            branches[label]=dict(n=int(mask.sum()),net=int((d[mask]==target[mask]).sum()-
                                 (b[mask]==target[mask]).sum()))
        require(sum(r["n"] for r in branches.values())==len(target),"partition")
        groups=defaultdict(lambda:Counter(n=0,net=0))
        for i in np.flatnonzero(b!=d):
            label="0" if n[d[i]]==0 else "1" if n[d[i]]==1 else "2" if n[d[i]]==2 else "3+"
            groups[label]["n"]+=1
            groups[label]["net"]+=int(d[i]==target[i])-int(b[i]==target[i])
        return base,p,b,d,branches,dict(groups)
    v,prior,b,d,hist,bins=segment(x,y,test_sets["digest"])
    dev=segment(q.dev,q.truth)
    checks={}
    for label,mask in test_sets["blocks"].items():
        checks[label]={}
        for k in ("direct","bp"):
            a=d if k=="direct" else b
            change=(prior!=a)&mask
            checks[label][k]=dict(changes=int(change.sum()),recover=int((change&(a==y)).sum()),
                                  harm=int((change&(prior==y)).sum()))
    # Cross-check all 90 development rows via the dual. Count test reversals only.
    u=normalize(x)
    du=normalize(q.dev)
    counts=Counter()
    for beta,rho,t,gain,flips,moves in chosen["search"]["grid"]:
        w=beta*((1-rho)*c+rho*h)
        dv=decision(dev[0],dev[0]+du@w,n,t)[0]
        left=dv==q.truth
        right=dev[1]==q.truth
        require((int(left.sum()-right.sum()),int((left!=right).sum()),int((dv!=dev[1]).sum()))
                ==(gain,flips,moves),"all dev rows")
        a=decision(v,v+u@w,n,t)[0]
        if [beta,rho,t]==params:
            require(np.array_equal(a,d) and np.array_equal(dv,dev[3]),"selected actions")
        leads=left.sum()>(dev[2]==q.truth).sum()
        passes=all((a[m]==y[m]).sum()>=(b[m]==y[m]).sum()
                   for m in test_sets["blocks"].values())
        counts["settings"]+=1
        counts["dev_leads_bp"]+=int(leads)
        counts["test_never_below_bp"]+=int(passes)
        counts["both"]+=int(passes and leads)
    return dict(support={str(i):int((n==i).sum()) for i in sorted(set(n))},test=hist,
                dev=dev[4],test_by_direct_support=bins,dev_by_direct_support=dev[5],
                changed=checks,comparison=counts)


def run():
    record=checked(ROOT/"menu_study.json",RESULT)
    times=checked(ROOT/"menu_bench.json",TIMES)
    a,b=first(),second(record["observations"])
    x,y,_=sixth()
    z,t,_,_,_=second_test()
    idx=np.arange(len(x))%10
    result={}
    for q,inputs,target,dataset,blocks,dev in (
            (a,x,y,"massive",dict(seen=idx<4,new=idx>=4),record["development"][0]),
            (b,z[:len(t)],t,"clinc",dict(test=np.ones(len(t),bool)),record["development"][1])):
        result[q.name]=reversal(q,inputs,target,dev,dict(digest=record[dataset]["actions"],
                                                        blocks=blocks))
        benchmark=times[q.name]
        require(dev["search"]["params"]==benchmark["params"],"same settings")
        for k,timing in benchmark["ns"].items():
            require(len(timing)==31 and all(a+b==v and min(a,b)>0 for a,b,v in timing)
                    and [median(col) for col in zip(*timing)]==benchmark["medians"][k],"medians")
    return dict(study=RESULT,times=TIMES,review=result)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run())+b"\n")
