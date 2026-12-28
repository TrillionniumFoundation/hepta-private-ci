"""Score the locked C and extension separately. No fitting, no selection with evaluation data."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json,sys
from reg121_freeze import read,sets,DOMAINS,FROZEN
from lineage_source import check,digest,wire

RULES=("incumbent","qwen","A","B","all","robust","formula","actual")


def report(items,field):
    n=0
    hits=Counter({name:0 for name in RULES})
    oracle=0
    rescue=Counter()
    for item in items:
        y=item[field]
        n+=len(y)
        support=sum(y)
        oracle+=max(support,len(y)-support)
        for key,act in zip(RULES,item["actions"],strict=True):
            hits[key]+=support if act else len(y)-support
        proposal,act=item["proposal"],item["actions"][-1]
        sub="took" if act else "veto" if proposal else "no_proposal"
        rescue[sub+"_n"]+=len(y)
        rescue[sub+"_qwen_minus_parent"]+=2*support-len(y)
    best=max(hits[x] for x in RULES[:6])
    return dict(n=n,correct=dict(hits),best_controls=[x for x in RULES[:6] if hits[x]==best],
                delta=hits["actual"]-best,one_route_per_group_oracle=oracle,
                missed=oracle-hits["actual"],by_origin=dict(rescue))


def score(choices):
    f,raw,log=read("frozen"),read("labels"),read("review")
    check(digest(f)==FROZEN and raw["frame"]==f["frame"])
    y=list(map(int,raw["labels"]))
    by=sets(f["results"])
    samples=[]
    summary={}
    agreements={}
    def eligible(i):
        p,q=f["results"][i][:2]
        check(p!=q)
        return int(y[i]==q)
    for tag in DOMAINS:
        same=by[tag]["same"]
        agreements[tag]=[len(same),sum(f["results"][i][0]==y[i] for i in same)]
        entries=by[tag]["slots"]
        rows=[]
        for i,(slot,actual) in enumerate(zip(entries,log[tag]["actual"],strict=True)):
            a=sum(map(eligible,slot["a"]))
            b=sum(map(eligible,slot["b"]))
            c=eligible(slot["c"])
            proposal,used,hit,receipts=actual
            check(hit==int(used==c) and receipts in (6,7))
            actions=[0,1,*choices(a,b),used]
            check(len(actions)==len(RULES) and set(actions)<={0,1})
            extras=list(map(eligible,slot["extended"]))
            rows.append(dict(domain=tag,slot=i,a=a,b=b,c=[c],extension=extras,combined=[c]+extras,
                             actions=actions,proposal=proposal,receipts=receipts))
        summary[tag]={t:report(rows,t) for t in ("c","extension","combined")}
        samples.extend(rows)
    total={t:report(samples,t) for t in ("c","extension","combined")}
    adopted=sum(r["receipts"]==7 for r in samples)
    decided=len(samples)
    check(total["c"]["n"]==24 and total["extension"]["n"]==245 and decided==24)
    check(total["combined"]["n"]+24*8+sum(a[0] for a in agreements.values())==len(y))
    details=[[r["domain"],r["slot"],r["a"],r["b"],r["proposal"],r["actions"][-1],r["c"][0],
              len(r["extension"]),sum(r["extension"])] for r in samples]
    return dict(domains=summary,totals=total,agreements=agreements,adopted=adopted,
                used_qwen=sum(r["actions"][-1] for r in samples),kept=decided-adopted,
                proposed=sum(r["proposal"] for r in samples),
                unexpected_a=sum(r["proposal"]!=int(r["a"]>=2) for r in samples),
                unexpected_final=sum(r["actions"][-1]!=r["actions"][-2] for r in samples),
                passed=0<adopted<decided and total["c"]["delta"]>0,slots=details,
                cpu_children_us=sum(log[t]["cpu_children_us"] for t in DOMAINS),
                cpu_driver_us=sum(log[t]["cpu_driver_us"] for t in DOMAINS),
                panel_wall_ns=sum(log[t]["panels_ns"] for t in DOMAINS),
                operator_wall_ns=sum(log[t]["channel_ns"] for t in DOMAINS),
                mutations_rejected=sum(log[t]["mutations_rejected"] for t in DOMAINS))


def evaluate():
    if len(sys.argv)==1:
        from reg121_policy import reference
        return score(reference)
    from reg121_policy import load,apply
    import os
    fds,fn=load(Path(sys.argv[1]))
    try:
        return score(lambda a,b:apply(fn,a,b))
    finally:
        for fd in fds:
            os.close(fd)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(evaluate()))
