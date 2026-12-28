"""Evaluate committed mappings and replay new vs previous learners on generation one."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from lineage_rule import D,fit,output,predict
from lineage_source import GEN,SITES,check,digest,events,show,wire

LOCK="756e0bd0184ee733b1f732fd6a4ec7bdfb5a0ea9f68606299ad2267b7e9c10c5"
SWAPS=("previous","reset","pure","shuffle")
MAIN=("E","R","cache","relative","absolute","level","gap","mix","hard","Jeffreys")


def apply(fold,choice):
    model=fit(fold["A"])
    def entry(k):
        return output(predict(model,k),k[2],k[3],choice["used"])
    frozen={k:entry(k) for k in product(range(24),range(2),range(2),range(2))}
    check({name:digest([r[name] for r in frozen.values()]) for name in next(iter(frozen.values()))}
          ==choice["maps"])
    total=Counter()
    changes=Counter()
    worst=Counter()
    forecast=[]
    labels=[]
    for i,day in enumerate(fold["C"]):
        for h,w,x,z,y in day:
            row=frozen[h,w,x,z]
            forecast.append([i,h,w,x,z,row])
            labels.append([i,h,y])
            new=(row["new"]-D*y)**2
            for k,v in row.items():
                cost=(v-D*y)**2
                total[k]+=cost
                changes[k]+=int(v!=row["new"])
                worst[k]=max(worst[k],new-cost)
    n=len(labels)
    return dict(n=n,per_day=[len(d) for d in fold["C"]],positive=sum(y for i,h,y in labels),
                forecast=digest(forecast),labels=digest(labels),loss=total,changes=changes,worst=worst)


def pooled(cases):
    n=sum(case["n"] for case in cases)
    if n==0:
        return dict(n=0)
    keys=next(r["loss"] for r in cases if r["n"])
    check(all(set(r["loss"])==set(keys) or r["n"]==0 for r in cases))
    loss={k:sum(r["loss"].get(k,0) for r in cases) for k in keys}
    delta={k:v-loss["new"] for k,v in loss.items()}
    return dict(n=n,loss=loss,advantage=delta,changes={k:sum(r["changes"].get(k,0) for r in cases)
                for k in keys},mean={k:f"{a/(D*D*n):.12f}" for k,a in loss.items()})


def family(rows):
    return {site or "all":pooled([entry for key,entry in rows if key!=site])
            for site in (None,*SITES)}


def strict(tables,arms):
    return all(r["n"] and all(r["advantage"][k]>0 for k in arms) for r in tables.values())


def run(ab,c,path):
    raw=path.read_bytes()
    check(sha256(raw).hexdigest()==LOCK)
    plan=json.loads(raw)
    check(show(ab,"AB")==plan["manifest"])
    record=show(c,"C")
    main={}
    retention={}
    ok=True
    for site in SITES:
        main[site]={}
        retention[site]={}
        for g in GEN:
            row=plan["track"][site][g-1]
            fold=events(ab,site,g,c)
            prior={k:fold[k] for k in ("A","B")}
            check(digest(prior)==row["input"] and not row["empty"])
            if g==1:
                first=fold
            current=apply(fold,dict(maps=row["maps"],used=row["selection"]["used"]))
            retained=apply(first,row["retention"])
            ok=ok and row["complete"] and current["n"]>=378 and min(current["per_day"])>0
            main[site][g]=current
            retention[site][g]=retained
    summary=family([(s,main[s][g]) for s in SITES for g in GEN])
    aggregate={g:family([(s,main[s][g]) for s in SITES]) for g in GEN}
    recall={g:pooled([retention[s][g] for s in SITES]) for g in GEN}
    return dict(lock=LOCK,manifest=record,scale=D*D,site=main,retention=retention,all=summary,
                rounds=aggregate,recall=recall,coverage=bool(ok),forecast=bool(ok and strict(summary,MAIN)),
                transfer=bool(ok and all(strict(aggregate[g],SWAPS) and
                    recall[g]["advantage"]["previous"]>=0 for g in (2,3,4))))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
