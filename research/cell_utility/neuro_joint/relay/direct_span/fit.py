"""Fixed 26-column comparison and maximum affordable widths under each old and new cap."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..direct_line.dyadic import prepare
from ..direct_pcg.solver import partition
from ..fit import stamp
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .lock import HERE,bind
from .solver import solve
from .wire import configurations,cost


def panel(rows,index,reference,center,anchor,key,models):
    old,tight = reference["total"]["bitmap"],reference["cap"]
    widths,methods = configurations(tight,old)
    variants = {}
    clocks = dict(integer_bytes=[prepare(a,y).size() for a,y in rows],
                  retained_rows=sum(a.nbytes+y.nbytes for a,y in rows))
    for i in range(len(methods)):
        name = tuple(methods)[(i+index)%len(methods)]
        kind,d = methods[name]
        cap = tight if cost(d)<=tight else old
        model,record,clocks[name] = solve(rows,cap,center,anchor,kind,d)
        if model is not None:
            models[key+"_"+name] = model
        record.update(d=d,under_tight=cost(d)<=tight,under_old=cost(d)<=old)
        variants[name] = record
    return dict(old=old,tight=tight,widths=widths,variants=variants),clocks


def fit(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    source,prior,old,costs,baseline = bind(relay,reduction,compact,teacher,stack,direct,pcg,line)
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
                panels[key],timing[key] = panel(local,len(panels),costs["panels"][key],old[key+"_center"],
                                                baseline[key+"_a8"],key,models)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"span.npz",**models)
    elapsed = dict(total=perf_counter_ns()-start,panels=timing)
    (folder/"fit.json").write_text(json.dumps(elapsed,sort_keys=True,separators=(",",":")))
    return dict(source=source,stamp=stamp(models),panels=panels)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
