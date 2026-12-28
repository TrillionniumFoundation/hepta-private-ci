"""Retrospective comparison. A stage change and a single task's choice are distinct."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import json,sys
from lineage_source import check,digest,wire
from reg83_native import load,bank,choose,Q,P
from reg83_cpu import nearest
from reg80_score import summary

ROOT=Path(__file__).resolve().parent


def read(key):
    return json.loads((ROOT/(key+".json")).read_bytes())


def prior(counts):
    m,u=counts
    return nearest(Q*(1+u),m+2)


def gate(old,past,batch):
    # Fit candidate using all previous A. Use just the latest completed B pairs to compare.
    target=tuple(past)
    p,r=prior(old),prior(target)
    costs=[sum((pred-y*Q)**2 for _,b,d,_ in batch for y in (b,d)) for pred in (p,r)]
    active=target if costs[1]<costs[0] else old
    return active,[list(old),list(target),p,r,int(active!=old),costs[0]-costs[1]]


def forward(fn,active,a,k):
    m,u=active
    p=prior(active)
    new=choose(fn,p,bank(fn,m,u,a,p),k)
    free=nearest(Q*(1+u+a+k),m+5)
    return new,free,p


def replay(fn,groups,truth,ref):
    parts=[[[truth[t] for t in row] for row in group] for group in groups]
    prefix=[]
    incumbent=(0,0)
    clock=[]
    audit=[]
    kept=Counter()
    entries=[]
    for i,batch in enumerate(parts):
        m=len(prefix)
        u=sum(z[0] for z in prefix)
        past=(m,u)
        hits=sum(sum(z[:3]) for z in prefix)
        if i:
            incumbent,event=gate(incumbent,past,parts[i-1])
            audit.append(event)
        def score(items,report):
            out=Counter()
            for a,b,d,c in items:
                k=b+d
                current,direct,pre=forward(fn,past,a,k)
                guarded,matched,parent=forward(fn,incumbent,a,k)
                nohistory=forward(fn,(0,0),a,k)[0]
                fixed=choose(fn,P,bank(fn,m,u,a,P),k)
                strong=nearest(Q*(1+hits+a+k),3*m+5)
                scores=dict(history=current,direct=direct,prior=pre,guarded=guarded,
                            selected_direct=matched,selected_prior=parent,reset=nohistory,
                            fixed=fixed,all_ab=strong)
                out.update({key:(x-Q*c)**2 for key,x in scores.items()})
                if report:
                    entries.append([m,u,*incumbent,a,b,d,c,*scores.values()])
                    kept.update(dict(history=int(pre==current),guarded=int(parent==guarded),
                                     fixed=int(fixed==P),tasks=1))
            return dict(out)
        now=score(batch,i>0)
        old=score(parts[0],False)
        check([now["fixed"],old["fixed"]]==ref["project"][i])
        clock.append((now,old))
        prefix.extend(batch)
    means={k:F(sum(x[k] for x,_ in clock[1:]),kept["tasks"]*Q**2) for k in clock[0][0]}
    drift={k:F(clock[-1][1][k]-clock[0][1][k],len(parts[0])*Q**2) for k in means}
    return means,drift,dict(stage=audit,kept=dict(kept),trace=digest(entries))


def run(fn,field):
    identifiers=read("reg80_frame")[field]["ids"]
    groups=read("reg80_calendar")[field]["stages"]
    old=read("reg82_score")[field]
    detail={}
    new=[]
    change=[]
    transitions=Counter()
    hist=Counter()
    check(sorted(t for g in groups for row in g for t in row)==sorted(identifiers))
    for i,row in enumerate(read("reg81_subset")["records"][field]):
        if row["status"]!="complete":
            continue
        labels=dict(zip(identifiers,map(int,row["bits"]),strict=True))
        check(len(labels)==len(identifiers) and row["index"]==i)
        now,drift,traces=replay(fn,groups,labels,old["details"][str(i)])
        detail[i]=traces
        new.append(now)
        change.append(drift)
        hist.update(traces["kept"])
        for prior_state,target,p,r,take,gap in traces["stage"]:
            check((gap>0)==bool(take))
            transitions.update(dict(update=take,stay=1-take,tie=int(gap==0),same_value=int(p==r)))
    report=summary(new,"history")
    check(hist["tasks"]==old["n"] and report["mean"]["fixed"]==old["new"]["mean"]["project"])
    check(report["mean"]["direct"]==old["new"]["mean"]["direct"])
    return dict(new=report,guarded=summary(new,"guarded"),drift=summary(change,"history"),
                task_kept=dict(hist),transitions=dict(transitions),details=detail)


if __name__=="__main__":
    handles=[]
    fn=load(Path(sys.argv[1]),handles)
    sys.stdout.buffer.write(wire({k:run(fn,k) for k in read("reg81_subset")["records"]}))
