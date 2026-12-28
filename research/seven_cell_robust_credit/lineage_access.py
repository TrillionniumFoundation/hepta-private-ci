"""Compute paid-query capacities and oracle moments. C is used for hindsight only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_rule import S,blocks,distance,fit,inputs
from lineage_source import GEN,SITES,check,events,wire


def moments(group):
    l=[sum((p[i]-S*y)**2 for p,y in group) for i in range(6)]
    return l+list(distance([p for p,y in group]))


def account(entry,groups,names):
    size=list(map(len,groups))
    record=entry["gepa"]
    billed={}
    visits=reads=0
    for tag,ids,costs in record["trace"]:
        j=names.index(tag)
        for i,score in zip(ids,costs,strict=True):
            visits+=1
            reads+=size[i]
            check(sum((p[j]-S*y)**2 for p,y in groups[i])==score)
            check(billed.setdefault((tag,i),score)==score)
    paid=entry["paid"]
    check((paid["sizes"],paid["calls"],paid["reads"])==(size,visits,reads))
    accepted=record["accepted"]
    k=len(accepted)
    t,v=sum(size[:6]),sum(size[6:])
    check(set(billed)=={(n,i) for i in range(10) for n in names if i<6 or n in accepted})
    check((visits,reads)==(60+4*k,10*t+k*v))
    unique=sum(size[i] for _,i in billed)
    check(unique==6*t+k*v)
    return dict(accepted=[names.index(n) for n in accepted],t=t,v=v,calls=visits,reads=reads,
                unique_calls=len(billed),unique_reads=unique,unseen_validations=4*(6-k),
                extra_reads=(6-k)*v,free_calls=visits-60,free_reads=reads-6*(t+v),
                within=visits>=60 and reads>=6*(t+v))


def run(ab,c,path):
    raw=path.read_bytes()
    check(sha256(raw).hexdigest()=="756e0bd0184ee733b1f732fd6a4ec7bdfb5a0ea9f68606299ad2267b7e9c10c5")
    rows=json.loads(raw)
    table={}
    for site in SITES:
        table[site]=[]
        for g in GEN:
            entry=rows["track"][site][g-1]
            days=events(ab,site,g,c)
            model=fit(days["A"])
            groups=blocks(inputs(model,days["B"]))
            a=account(entry,groups,rows["names"])
            train=moments(sum(groups[:6],[]))
            valid=moments(sum(groups[6:],[]))
            future=sum(inputs(model,days["C"]),[])
            check(train==entry["train"] and len(future)>0)
            check(all(y is None or x==y for x,y in zip(valid,entry["valid"],strict=True)))
            table[site].append(dict(train=train,valid=valid,future=moments(future),n=len(future),
                                    account=a))
    charges=[t["account"] for tasks in table.values() for t in tasks]
    tally={name:sum(a[name] for a in charges) for name in charges[0] if name!="accepted"}
    fixed={g:[site for site in SITES if table[site][g-1]["account"]["accepted"]==[0]] for g in GEN}
    return dict(sites=list(SITES),table=table,tally=tally,forced=fixed)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
