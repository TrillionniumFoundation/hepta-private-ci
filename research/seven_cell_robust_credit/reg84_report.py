"""Exact registered comparisons. Positive differences favor the inherited rule."""
from fractions import Fraction as F
from collections import Counter
import sys
from lineage_source import check,wire,digest
from reg84_calendar import read
from reg84_cases import CAL,Q,WEIGHTS,PROJECTS


def report(raw,family):
    part=CAL[family]
    records=[raw["records"][str(i)] for i in part if str(i) in raw["records"]]
    n=len(records)
    check(n>=2)
    methods=raw["methods"]
    check(methods[0]=="carry")
    bygroup=raw["projects"][family]
    later=range(1,4)
    denom=294*n*Q*Q
    new={}
    comparisons={}
    drift={}
    stage={}
    retention=[]
    counts=Counter()
    for r in records:
        for step,item in enumerate(r["moves"]):
            old,current=item[:2]
            counts["update" if old[0]!=current[0] else "hold"]+=1
        retention.append(r["totals"][4][0]-r["totals"][0][0])
    def ranges(v):
        return list(map(str,(min(v),max(v))))
    for j,name in enumerate(methods):
        costs=[sum(r["totals"][t][j] for r in records) for t in later]
        check(sum(costs)==sum(x[j+1] for x in bygroup.values()))
        stage[name]=[str(F(z,n*98*Q**2)) for z in costs]
        new[name]=str(F(sum(costs),denom))
        drift[name]=str(F(sum(r["totals"][4][j]-r["totals"][0][j] for r in records),n*98*Q**2))
        if j==0:
            continue
        rows=[[r["totals"][t][j]-r["totals"][t][0] for t in later] for r in records]
        diff=sum(map(sum,rows))
        delta=F(diff,denom)
        check(delta==F(new[name])-F(new["carry"]))
        remove=[F(diff-sum(row),denom-294*Q**2) for row in rows]
        drop=[F(diff-sum(x),n*196*Q**2) for x in zip(*rows,strict=True)]
        proj=[F(diff-(x[j+1]-x[1]),denom-x[0]*Q**2) for x in bygroup.values() if x[0]]
        comparisons[name]=dict(delta=str(delta),remove=ranges(remove),drop=ranges(drop),
                               project=ranges(proj),better=sum(sum(r)>0 for r in rows),
                               win=min(delta,*remove,*drop)>0)
    proposed=all(r["win"] for r in comparisons.values())
    qualifies=(n==len(part) and proposed and sum(retention)<=0 and min(counts["update"],counts["hold"])>0)
    active=[[WEIGHTS[t[1][0]] for t in r["moves"]] for r in records]
    per_group={}
    for g,x in bygroup.items():
        if x[0]:
            per_group[g]=dict(n=x[0],carry=str(F(x[1],x[0]*Q**2)),
                              vs_logit=str(F(x[1+methods.index("logistic")]-x[1],x[0]*Q**2)))
        else:
            per_group[g]=dict(n=0)
    return dict(expected=len(part),usable=n,positions=n*294,scores=new,stages=stage,change=drift,
                compare=comparisons,decisions=dict(counts),strengths=active,projects=per_group,
                all_controls=proposed,passed=qualifies)


if __name__=="__main__":
    raw=read("84_run")
    check(raw["logistic"]==digest(read("84_logit")) and raw["labels"]==digest(read("84_labels")))
    summaries={k:report(raw,k) for k in ("new","reused")}
    total={m:str(sum(F(o["scores"][m])*o["usable"] for o in summaries.values())/
                 sum(o["usable"] for o in summaries.values())) for m in raw["methods"]}
    sys.stdout.buffer.write(wire(dict(parts=summaries,all_means=total,source=digest(raw))))
