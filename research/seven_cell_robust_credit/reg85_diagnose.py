"""Counterfactual attribution with all five frozen-rule scores. No new rule is validated here."""
from fractions import Fraction as F
from collections import Counter
import sys
from lineage_source import check,digest,wire
from reg84_calendar import read
from reg84_cases import CAL,WEIGHTS,Q


def one(raw,idx):
    rows=raw["records"][str(idx)]
    columns=raw["methods"]
    trials=[]
    for j,edge in enumerate(rows["moves"]):
        active,new,proxy,_=edge
        left,right=active[0],new[0]
        feasible=[h for h in range(5) if abs(h-left)<=1]
        check(right in feasible and proxy[right]==min(proxy[h] for h in feasible))
        cost=rows["totals"][1+j]
        test=[cost[columns.index("w"+str(x))] for x in WEIGHTS]
        check(test[right]==cost[columns.index("carry")])
        low=min(test)
        best=min(test[h] for h in feasible)
        choice=test[right]-best
        access=best-low
        anchor=low-test[3]
        check(choice+access+anchor==test[right]-test[3])
        audit=dict(choice=choice,access=access,anchor=anchor,
                   gap=test[right]-test[3],gain=test[left]-test[right],
                   validated=proxy[left]-proxy[right],
                   update=int(left!=right),helped=int(test[right]<test[left]),
                   harmed=int(test[right]>test[left]),same=int(test[right]==test[left]),
                   proxy_optimal=int(choice==0),includes64=int(3 in feasible),
                   chosen64=int(right==3),lag_target=int(test[left]==low))
        trials.append(audit)
    return trials


def run(rows):
    keys=("choice","access","anchor","gap","gain","validated")
    def collect(data):
        tot=Counter()
        for r in data:
            tot.update(r)
        score={k:str(F(tot[k],len(data)*98*Q**2*(2 if k=="validated" else 1))) for k in keys}
        return dict(n=len(data),mean=score,counts={k:v for k,v in tot.items() if k not in keys})
    all_rows=[r for v in rows for r in v]
    changed=[r for r in all_rows if r["update"]]
    return dict(all=collect(all_rows),by_stage=[collect(r) for r in zip(*rows,strict=True)],
                changed=collect(changed))


if __name__=="__main__":
    raw=read("84_run")
    report=read("84_report")
    check(digest(raw)==report["source"])
    out={}
    for family in ("new","reused"):
        included=[i for i in CAL[family] if str(i) in raw["records"]]
        result=run([one(raw,i) for i in included])
        check(F(result["all"]["mean"]["gap"])==-F(report["parts"][family]["compare"]["w64"]["delta"]))
        out[family]=result
    sys.stdout.buffer.write(wire(out))
