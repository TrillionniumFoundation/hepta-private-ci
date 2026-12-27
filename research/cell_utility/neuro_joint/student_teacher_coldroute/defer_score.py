"""Compare admissible first-proposal partitions and future-information envelopes."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys

from .adjacent import read_model,unit_stats
from .commit import elapsed
from .defer import history,anchor,scenario,online,aliases,SCHEMES,TABLES
from .defer_pack import write,read,enabled
from .family_report import tables,baselines
from .judge import restore
from .routes import HERE,CASES,encode,valid


def samples(archive,case,model,record):
    state=sha256()
    rows=[]
    accounts=[]
    eligible=0
    for entry in history(archive,case,model):
        i,order,stream,side,_,blocks,usage=entry
        eligible+=anchor(state,*entry,model)
        accounts.append(usage)
        for idx,(_,keys,_),(z,_,actions) in zip(order,stream,blocks,strict=True):
            if not actions:
                continue
            prefix=online(keys,actions)
            if prefix is None:
                continue
            group=archive[idx]
            labels=aliases(z,tuple(h for h,*_ in group),len(prefix)-1,idx,len(rows))
            valid(labels[3]==(z,*prefix))
            gross,damage=unit_stats(group,actions)
            rows.append((i,side,labels,gross,damage,sum(actions)))
    valid(record==[state.hexdigest(),len(accounts),eligible] and eligible==len(rows))
    return rows,accounts


def partition(samples,key,n):
    banned=set()
    types=Counter()
    for i,side,labels,gross,harm,_ in samples:
        match=(side,labels[key])
        types[match]+=gross
        if harm:
            banned.add(match)
    table=[set(),set()]
    for pair,total in types.items():
        side,k=pair
        if pair not in banned and total>0:
            table[side].add(k)
    per=[0]*n
    loss=bad=hit=alerts=count=0
    for i,side,labels,gross,damage,positive in samples:
        if damage:
            bad+=1
        elif labels[key] in table[side]:
            count+=1
            per[i]+=gross
            alerts+=positive
            hit+=(gross+positive)//5
        else:
            loss+=gross
    valid(sum(per)==5*hit-alerts)
    meta=dict(types=len(types),banned=len(banned),damaged=bad,
              stored=sum(map(len,table)),opening=count,alerts=alerts,hits=hit,
              conflict=loss,gross=sum(per))
    return table,per,meta


def bill(case,per,accounts,extra,benchmark,original):
    _,_,col,rate,den,*_=CASES[case]
    learned=[x[0] if col==2 else x[5] for x in accounts]
    gains=[v*den-rate*(u+extra*int(col==7)) for v,u in zip(per,learned,strict=True)]
    return dict(ticks=sum(gains),net=str(Fraction(sum(gains),den)),
                wins=sum(v>b for v,b in zip(gains,benchmark,strict=True)),
                over_Z=sum(v>a for v,a in zip(gains,original,strict=True)),
                under_Z=sum(v<a for v,a in zip(gains,original,strict=True)),
                positive=sum(v>0 for v in gains),negative=sum(v<0 for v in gains))


def audit(archive,case,model,record,benchmark):
    rows,accounts=samples(archive,case,model,record)
    heads,reference=read_model(model["packet"],case)
    _,_,col,rate,den,*_=CASES[case]
    goods=[0]*len(accounts)
    for i,side,labels,gross,damage,_ in rows:
        if reference[side]&(1<<labels[0][0]):
            valid(not damage)
            goods[i]+=gross
    size=len(bytes.fromhex(model["packet"]))
    initial=[v*den-rate*(u[0] if col==2 else u[5]+size)
             for v,u in zip(goods,accounts,strict=True)]
    valid(model["training"]==[sum(initial),sum(v>b for v,b in zip(initial,benchmark,strict=True))])
    report={}
    totals={}
    for k,scheme in enumerate(SCHEMES):
        table,per,meta=partition(rows,k,len(accounts))
        totals[scheme]=per
        meta["relaxed"]=bill(case,per,accounts,8 if size else 0,benchmark,initial)
        if scheme in TABLES:
            out=write(case,heads,scheme,table)
            entries=read(case,heads,scheme,out)
            valid(table==entries)
            for _,side,labels,_,_,_ in rows:
                z=labels[0][0]
                valid((labels[k] in table[side])==enabled(z,labels[-1],scheme,entries[side]))
            meta["bytes"]=len(out)
            meta["sha256"]=sha256(out).hexdigest()
            meta["paid"]=bill(case,per,accounts if out else [[0]*6]*len(per),len(out),benchmark,initial)
        report[scheme]=meta
    valid(totals["Z"]==goods)
    for coarse,fine in (("Z","Z+first"),("Z","Z+at"),("Z+first","Z+past"),
                        ("Z+at","Z+past"),("past","Z+past"),
                        ("Z+past","Z+oracle"),("id","Z+id"),("Z","Z+id"),
                        ("Z+id","Z+id+past"),("Z+past","Z+id+past")):
        valid(all(x<=y for x,y in zip(totals[coarse],totals[fine],strict=True)))
    for seq in totals.values():
        valid(all(a<=b for a,b in zip(seq,totals["occurrence"],strict=True)))
    return dict(eligible=len(rows),families=len(archive)*len(accounts),scale=den,
                gross_original=sum(goods),gross_damaged=sum(v for _,_,_,v,d,_ in rows if d),
                first=len({keys[1][1] for _,_,keys,*_ in rows}),
                at=len({keys[2][1] for _,_,keys,*_ in rows}),
                delay=sum(len(keys[-1])-1 for _,_,keys,*_ in rows),
                max_delay=max((len(keys[-1])-1 for _,_,keys,*_ in rows),default=0),
                units=[sum(items) for items in zip(*accounts,strict=True)],
                schemes=report)


def run(repo):
    raw=(HERE/"defer_actions.json").read_bytes()
    record=json.loads(raw)
    digest,models=scenario()
    valid(record["source"]==digest)
    archive=restore(repo)
    benchmarks={case:baselines(page)[0].tolist() for case,page in tables()}
    result={case:audit(archive[CASES[case][0]],case,model,record["orders"][case],benchmarks[case])
            for case,model in models.items()}
    return dict(receipt=sha256(raw).hexdigest(),work=result)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    out=run(Path(sys.argv[1]))
    for suffix,record in (("",out),("_time",elapsed(start,cpu))):
        with (Path(sys.argv[2])/("defer_score"+suffix+".json")).open("xb") as f:
            f.write(encode(record))
