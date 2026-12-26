"""Fit and audit the original owners. Do not use held-out outcomes."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..direct_pcg.solver import partition
from ..fit import stamp
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .dyadic import prepare
from .lock import HERE,bind
from .solver import METHODS,initial,solve
from .wire import Ledger,wire_plan


FIELDS = ("alpha","accept","before","proposal_delta","upper_delta","after",
          "gradient","gradient_gap","objective","coefficients")


def gaps(rows,model,center):
    q = model.astype(float)-center
    difference = float(np.linalg.norm(q))
    gap = float(4.*(q@q)+sum(np.sum((a@q)**2) for a,_ in rows))
    loss = float(4.*(model.astype(float)@model.astype(float))+
                 sum(np.sum((a@model.astype(float)-y)**2) for a,y in rows))
    return dict(distance=difference,gap=gap,loss=loss)


def panel(rows,cap,center,index,models,key):
    variants,anchors,clocks = {},{},{}
    for start in (8,4):
        plan = wire_plan(start,start,False,cap)
        if plan["setup"]>cap:
            continue
        t0 = perf_counter_ns()
        link = Ledger(dict(plan,rounds=0))
        local,_ = initial(rows,link,start,False)
        clocks[f"a{start}"] = perf_counter_ns()-t0
        models[f"{key}_a{start}"] = local[0]
        anchors[str(start)] = dict(**link.receipt(0),**gaps(rows,local[0],center))
    clocks["integer_bytes"] = [prepare(a,y).size() for a,y in rows]
    clocks["retained_rows"] = sum(a.nbytes+y.nbytes for a,y in rows)
    for i in range(len(METHODS)):
        name = tuple(METHODS)[(index+i)%len(METHODS)]
        start,search,diagonal = METHODS[name]
        pair,record,clock = solve(rows,cap,start,search,diagonal)
        variants[name],clocks[name] = record,clock
        if pair is None:
            continue
        anchor,model = pair
        check(models[f"{key}_a{start}"].tobytes()==anchor.tobytes(),"same anchor")
        models[key+"_"+name] = model
        details = gaps(rows,model,center)
        head,tail = record["steps"][0],record["steps"][-1]
        check(abs(head[2]-anchors[str(start)]["loss"])<1e-9 and
              abs(tail[5]-details["loss"])<1e-9,"loss audit")
        check(details["gap"]<=tail[-2]+1e-9 and details["distance"]<=tail[-1]+1e-9,
              "central check")
        record.update(**details)
    return dict(cap=cap,anchors=anchors,variants=variants),clocks


def fit(archive,relay,reduction,compact,teacher,stack,direct,pcg,folder):
    source,prior,old,costs = bind(relay,reduction,compact,teacher,stack,direct,pcg)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter_ns()
    models,panels,timing = {},{},{}
    for domain in DOMAINS:
        rows,roster,audit = inventory(archive,domain,True)
        check(dict(roster=roster,audit=audit)==prior["inventory"][domain],"roster")
        for target in TEACHERS:
            heading = domain+"_"+target
            a,b = donors(target)
            train,meta = matched(rows[a],rows[b])
            check(meta==prior["panels"][heading]["training"],"matched rows")
            ids = task_ids(rows[a],rows[b],meta)
            for arm in ARMS:
                key = heading+"_"+arm
                x,y = train[arm]
                local = partition(x,y,ids)
                cap = costs["panels"][key]["cap"]
                center = old[key+"_center"]
                panels[key],timing[key] = panel(local,cap,center,len(panels),models,key)
                panels[key].update(average=gaps(local,old[key+"_average"],center),
                                   center=gaps(local,center,center))
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"line.npz",**models)
    elapsed = dict(total=perf_counter_ns()-start,panels=timing)
    (folder/"fit.json").write_text(json.dumps(elapsed,sort_keys=True,separators=(",",":")))
    return dict(source=source,stamp=stamp(models),fields=FIELDS,panels=panels)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
