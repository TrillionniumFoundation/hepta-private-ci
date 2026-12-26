"""Replay each scalar baseline at both round-matched and cap-matched settings."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..direct_line.dyadic import prepare
from ..direct_line.solver import initial
from ..direct_line.wire import Ledger,wire_plan
from ..direct_pcg.solver import partition
from ..direct_roots.search import solve
from ..fit import stamp
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .lock import HERE,bind
from .solver import METHODS,FIELDS,train
from .wire import budget


def scalar(rows,integer,cap,center,name):
    start = perf_counter_ns()
    link = Ledger(wire_plan(8,8,True,cap))
    x,d = initial(rows,link,8,True)
    beta,receipt,steps,v,_ = solve(rows,integer,link,x,d,center,name)
    fields = dict(spent=receipt["spent"],rounds=link.plan["rounds"],gap=v[2],
                  distance=v[3],accepted=v[0])
    return beta,fields,steps,perf_counter_ns()-start


def panel(key,rows,cap,old,center,models,prior,trace,index):
    start = perf_counter_ns()
    integer = [prepare(a,y) for a,y in rows]
    elapsed = perf_counter_ns()-start
    variant,scalar_runs = {},{}
    clocks = dict(integer=elapsed,integer_bytes=sum(v.size() for v in integer))
    plan = budget(cap)
    for i in range(len(METHODS)):
        name = METHODS[(i+index)%len(METHODS)]
        model,record,clock = train(rows,integer,cap,center,name)
        variant[name] = record
        clocks[name] = clock
        if model is not None:
            models[key+"_"+name] = model
    for name in ("diagonal","history"):
        if not plan["rounds"]:
            continue
        short = 7735+5845*plan["rounds"]
        check(short<=cap,"matched count")
        for mode,limit in (("count",short),("cap",cap)):
            tag = name+"_"+mode
            beta,values,steps,clock = scalar(rows,integer,limit,center,name)
            original = key+"_0_"+name
            check(steps==trace[original][:len(steps)],"scalar steps")
            if mode=="cap":
                check(beta.tobytes()==prior[original].tobytes(),"scalar model")
            models[key+"_"+tag] = beta
            clocks[tag] = clock
            scalar_runs[tag] = values
    return dict(variants=variant,scalar=scalar_runs,cap=cap,old=old),clocks


def fit(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,roots,folder):
    source,prior,reference,costs,base,trace,frozen = bind(
        relay,reduction,compact,teacher,stack,direct,pcg,line,roots)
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
                record = frozen["panels"][key]["roots"][0]
                cap = costs["panels"][key]["cap"]
                check(cap==record["plan"]["cap"],"reference budget")
                panels[key],timing[key] = panel(key,local,cap,record["old"],reference[key+"_center"],
                                                models,base,trace,len(panels))
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"krylov.npz",**models)
    elapsed = dict(total=perf_counter_ns()-start,panels=timing)
    (folder/"fit.json").write_text(json.dumps(elapsed,sort_keys=True,separators=(",",":")))
    return dict(source=source,stamp=stamp(models),fields=FIELDS,panels=panels)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
