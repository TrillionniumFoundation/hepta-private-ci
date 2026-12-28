"""Post-hoc replays on unchanged REG80 schedules and the REG81 intersection."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import json
import sys
from lineage_source import check,digest,wire
from reg80_kernel import Q,P,carry,select,read,nearest
from reg80_score import mean,summary
from reg82_native import project,load


def replay(fn,columns,schedule,record):
    data=dict(zip(columns,map(int,record["bits"]),strict=True))
    check(len(set(columns))==len(columns) and set(data.values())<={0,1})
    ids=[x for stage in schedule for four in stage for x in four]
    check(len(ids)==len(set(ids))==len(columns) and set(ids)==set(columns))
    first,prior=None,[]
    pieces=[Counter() for _ in range(3)]
    stages=[]
    unsigned=[]

    def score(batch,report=False):
        m,u=len(prior),sum(prior)
        totals=Counter()
        for a,b,y,c in batch:
            k=b+y
            banks=(carry(fn,m,u,a),project(fn,m,u,a),project(fn,0,0,a))
            old,new,reset=[select(fn,bank,b,y) for bank in banks]
            best=nearest(1+u+a+k,m+5)
            totals.update({tag:(x-Q*c)**2 for tag,x in
                           zip(("carry","project","reset","direct"),(old,new,reset,best),strict=True)})
            if report:
                r=pieces[k]
                r.update(dict(n=1,changed=int(old!=new),keep=int(new==P),positive=c,
                              improves=int(abs(new-Q*c)<abs(old-Q*c)),
                              worsens=int(abs(new-Q*c)>abs(old-Q*c)),
                              old_minus_new=F((old-Q*c)**2-(new-Q*c)**2,Q**2)))
                delta=F(new-best,Q)
                cross=2*delta*(F(best,Q)-c)
                r["squared"]+=delta**2
                r["cross"]+=cross
                r["new_minus_direct"]+=F((new-Q*c)**2-(best-Q*c)**2,Q**2)
                check(r["squared"]+r["cross"]==r["new_minus_direct"])
                unsigned.append([m,u,a,b,y,c,old,new,reset,best])
        return dict(totals)

    for j,groups in enumerate(schedule):
        batch=[tuple(data[x] for x in group) for group in groups]
        if first is None:
            first=batch
        item=dict(before=[len(prior),sum(prior)],n=len(batch),new=score(batch,j>0),old=score(first))
        if j==0:
            check(item["new"]["project"]==item["new"]["reset"]==item["new"]["carry"])
        stages.append(item)
        prior.extend(x[0] for x in batch)
    return stages,pieces,digest(unsigned)


def run(fn,field,labels):
    frame=read("reg80_frame")
    base=read("reg81_score")
    check(labels["frame"]==digest(frame) and base["labels"]==digest(labels))
    scores=[]
    drift=[]
    by_k=[Counter() for _ in range(3)]
    details={}
    size=sum(read("reg80_calendar")[field]["sizes"][1:])
    for index,row in enumerate(labels["records"][field]):
        if row["status"]!="complete":
            continue
        check(row["index"]==index)
        stages,parts,pin=replay(fn,frame[field]["ids"],read("reg80_calendar")[field]["stages"],row)
        original=base["scores"][field]["details"][str(index)]["stages"]
        for v,w in zip(stages,original,strict=True):
            for key in ("n","before"):
                check(v[key]==w[key])
            for clock in ("new","old"):
                for key in ("carry","direct","reset"):
                    check(v[clock][key]==w[clock][key])
        for a,b in zip(by_k,parts,strict=True):
            a.update(b)
        t=stages[0]["new"]
        score={k:F(sum(z["new"][k] for z in stages[1:]),size*Q**2) for k in t}
        change={k:F(stages[-1]["old"][k]-t[k],stages[0]["n"]*Q**2) for k in t}
        scores.append(score)
        drift.append(change)
        details[index]=dict(rows=pin,project=[[s[h]["project"] for h in ("new","old")] for s in stages])
    n=len(scores)*size
    check(n==sum(z["n"] for z in by_k))
    report=summary(scores,"project")
    check(sum(z["new_minus_direct"] for z in by_k)==n*(F(report["mean"]["project"])-F(report["mean"]["direct"])))
    check(sum(z["old_minus_new"] for z in by_k)==n*(F(report["mean"]["carry"])-F(report["mean"]["project"])))
    out=[{k:(str(v/n) if isinstance(v,F) else v) for k,v in row.items()} for row in by_k]
    return dict(details=details,new=report,old=summary(drift,"project"),by_k=out,n=n)


if __name__=="__main__":
    handles=[]
    fn=load(Path(sys.argv[1]),handles)
    labels=read("reg81_subset")
    sys.stdout.buffer.write(wire({k:run(fn,k,labels) for k in labels["records"]}))
