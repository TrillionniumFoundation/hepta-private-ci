"""Read each of six paired logs. Compare both HIA kernels and all frozen baselines in rational units."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from reg57_bank import freeze,choose,load as bank
from reg72_contract import ids,Q
from reg72_review import review
from reg73_review import load as finite


def brief(x):
    return str(x)


def describe(values):
    check(len(values)==48)
    total=sum(values)
    delete=[(total-v)/47 for v in values]
    batch=[sum(values[8*j:8*j+8]) for j in range(6)]
    drop=[(total-s)/40 for s in batch]
    return dict(mean=brief(total/48),sum=brief(total),batches=[brief(s/8) for s in batch],
                omit_batch=list(map(brief,drop)),omit_one=[brief(min(delete)),brief(max(delete))],
                strict=total>0 and min(drop)>0 and min(delete)>0,
                sign=[sum(x>0 for x in values),sum(x<0 for x in values),values.count(0)])


def audit(logs,native57,native73,known=None):
    handles,head,pick=bank(native57)
    other,table=finite(native73)
    check(handles and other)
    rows=[]
    reports=[]
    seen=set()
    choices=Counter()
    outcomes=Counter()
    check(len(logs)==6)
    for j,raw in enumerate(logs):
        check(raw["relay"]["ix"]==j)
        verified=review(raw,known)
        reports.append(verified)
        assignment,first,b1,replica,b2,last,target,cold=[r[2] for r in raw["actor"][1:-1]]
        frames=[v[1] for v in [assignment,first,b1,replica,b2,last,target,cold]]
        for index,data in enumerate(zip(*frames,strict=True)):
            (k,a),left,(_,_,b),right,(_,_,d),forecast,(_,_,c),record=data
            check(k==ids(j)[index])
            for v in (k,left[1],right[1],forecast[1],left[2],right[2],forecast[2],record[3]):
                check(v not in seen)
                seen.add(v)
            q=freeze(head,Q//8,3*Q//8,a)
            check(tuple(q)==tuple((1+2*(a+i))*(Q//8) for i in (1,0,2)))
            num=choose(pick,q,[b,d])
            check(num==forecast[6][1]==record[2][3]==Q*(1+2*(a+b+d))//8)
            check(forecast[3]==record[1][4] and forecast[4]==record[1][5])
            prior=F(forecast[4],Q)
            retained=forecast[5]
            check(retained==(a!=b))
            deployed=F(forecast[3],Q)
            check(deployed==(prior if retained else a))
            estimated=dict(parent=prior,candidate=F(a),actual=deployed,
                           direct2=F(2*(a+b)+1,6),bank=F(num,Q),half=F(1,2),
                           laplace=F(1+a+b+d,5),finite2=F(table(2,a+b),Q),
                           finite3=F(table(3,a+b+d),Q))
            err={k0:(p-c)**2 for k0,p in estimated.items()}
            diff=err["direct2"]-err["bank"]
            prev=estimated["direct2"]
            check(diff==(d-prev)*(8*(c-prev)-(d-prev))/16)
            action="keep" if retained else "adopt"
            check(err["candidate"]!=err["parent"])
            correct=err["actual"]==min(err["candidate"],err["parent"])
            choices[(action,"right" if correct else "wrong")]+=1
            outcomes[(a,b,d,c)]+=1
            rows.append((k,[a,b,d,c],action,correct,err))
    check(len(rows)==48 and len(seen)==48*8)
    losses={n:[r[4][n] for r in rows] for n in rows[0][4]}
    comparisons={}
    for base,new in (("direct2","bank"),("parent","actual"),("actual","bank"),
                     ("direct2","finite2"),("bank","finite3"),("finite2","finite3"),
                     ("laplace","bank"),("half","bank")):
        comparisons[base+"_minus_"+new]=describe([a-b for a,b in zip(losses[base],losses[new],strict=True)])
    observed=[(x[0],x[1],x[2],x[3],{n:str(v) for n,v in x[4].items()}) for x in rows]
    totals={n:brief(sum(v)/48) for n,v in losses.items()}
    return dict(reports=reports,rows=digest(observed),loss=totals,
                protocol=all(any(r[2]==key for r in rows) for key in ("keep","adopt")),
                action={"_".join(k):v for k,v in sorted(choices.items())},
                outcomes={"".join(map(str,k)):v for k,v in sorted(outcomes.items())},
                comparisons=comparisons,authority=False)


if __name__=="__main__":
    p=Path(__file__).resolve().parent
    logs=[json.loads((p/f"reg72_batch{i}.json").read_bytes()) for i in range(6)]
    known=None
    if len(sys.argv)==4:
        from reg72_inputs import panel
        known,receipt=panel(Path(sys.argv[3]))
        check(wire(receipt)==(p/"reg72_fetch.json").read_bytes())
    else:
        check(len(sys.argv)==3)
    sys.stdout.buffer.write(wire(audit(logs,Path(sys.argv[1]),Path(sys.argv[2]),known)))
