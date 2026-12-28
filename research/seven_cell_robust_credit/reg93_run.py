"""Run the registered synthetic V6 experiments. Use a separate timing file per host."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from time import process_time_ns as now
import json,sys
import numpy as np
from lineage_source import check,digest,wire
from reg93_plan import ORIGINAL,EXTRA,MIX,schedule,plan
from reg93_memory import canonical,rows,fit,mixed,restore,score
from reg93_edit import edit

METHODS=["recent","replay","thin","mix2","mix4","mix6","edit","exact"]
GRIDS={f"mix{k}":schedule(k) for k in MIX}


def reference(group):
    raw=canonical({k:[v,[e]] for k,v,e in group})
    check(len(json.loads(raw))==len(group))
    return raw


def lookup(raw,group):
    store=json.loads(raw)
    hits=[int(store.get(k)==[y,[e]]) for k,y,e in group]
    check("unwritten" not in store)
    return [sum(hits[:24]),sum(hits[24:])]*2+[0,0]


def single(seed,position,clock):
    original=rows(seed)[:32]
    group=sorted(original[:24])+sorted(original[24:])
    parent=restore(fit(group[:24],seed))
    catalog=sorted([dict(factor=k,label=f"group-{k}") for k in {v["factor"] for _,v,_ in group}],
                   key=canonical)
    truth={x:e for x,y,e in group}
    parent_id=parent.parameters_digest()
    scores={}
    ids={}
    inits=set()
    norm=None
    for name in METHODS[position:]+METHODS[:position]:
        t=now()
        if name=="recent":
            c=fit(original[24:],seed,parent,catalog)
        elif name in ("replay","thin"):
            c=fit(sorted(group),seed,parent,steps=400 if name=="replay" else 100)
        elif name in GRIDS:
            c=mixed(group,seed,parent,GRIDS[name])
        elif name=="edit":
            try:
                c,norm=edit(group,seed,parent)
            except (np.linalg.LinAlgError,ValueError,FloatingPointError) as exc:
                c,norm=None,dict(reason=type(exc).__name__)
        else:
            check(name=="exact")
            raw=reference(group)
        clock["make_ns"][name]+=now()-t
        if name=="exact":
            ids[name]=digest(group)
            size=len(raw)
            t=now()
            scores[name]=lookup(raw,group)
        elif c is None:
            check(name=="edit")
            ids[name]=None
            scores[name]=[0]*6
            size=0
            t=now()
        else:
            receipt=c.training_receipt
            check(c.catalog==catalog and c.lineage_sources==sorted(truth.values()))
            check(receipt["parent_parameters"]==parent_id)
            inits.add(receipt["initial_parameters"])
            if name!="edit":
                check(receipt["examples_seen"]==(12800 if name=="replay" else 3200))
                check(receipt["steps"]==(100 if name=="thin" else 400))
            ids[name]=c.parameters_digest()
            size=len(c.to_bytes())
            t=now()
            scores[name]=score(c,group)
        clock["read_check_ns"][name]+=now()-t
        clock["artifact_bytes"][name]+=size
    check(len(inits)==1 and parent.parameters_digest()==parent_id)
    check(scores["exact"]==[24,8,24,8,0,0])
    return dict(seed=seed,classes=len(catalog),old_classes=len(parent.catalog),pins=digest(ids),
                values=[scores[name] for name in METHODS]),norm


def summary(rows):
    tally={}
    for i,key in enumerate(METHODS):
        tally[key]=[sum(col) for col in zip(*(r["values"][i] for r in rows),strict=True)]
    idx=METHODS.index("mix6")
    old=[r["values"][idx][0]-r["values"][0][0] for r in rows]
    new=[r["values"][idx][1]-r["values"][0][1] for r in rows]
    return dict(n=len(rows),scores=tally,old_gain=sum(old),delete_one_min=sum(old)-max(old),
                gains=sum(n>0 for n in old),losses=sum(n<0 for n in old),new_min=min(new),
                passed=bool(sum(old)>0 and sum(old)>max(old) and min(new)>=0),
                expanded=sum(r["old_classes"]!=r["classes"] for r in rows))


def run(prefix):
    check(plan()["replication"]==EXTRA)
    entries=[]
    measurements={}
    audits={}
    for key,seeds in [("original",ORIGINAL),("replication",EXTRA)]:
        cost={k:Counter() for k in ("make_ns","read_check_ns","artifact_bytes")}
        part=[]
        for i,seed in enumerate(seeds):
            item,proof=single(seed,i%len(METHODS),cost)
            part.append(item)
            audits[seed]=proof
        measurements[key]=cost
        entries.append(dict(profile=summary(part),rows=part))
    result=dict(methods=METHODS,plan=digest(plan()),original=entries[0],replication=entries[1])
    for suffix,value in [("timing",dict(numpy=np.__version__,cost=measurements)),
                         ("edits",audits)]:
        with Path(prefix+"_"+suffix+".json").open("xb") as out:
            out.write(wire(value))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run("reg93")))
