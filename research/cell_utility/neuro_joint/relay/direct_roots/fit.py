"""Recompute upload bills for the hypothetical root, then fit matched-length updates."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS,root
from ..direct_line.dyadic import prepare
from ..direct_line.solver import PRIMARY
from ..direct_pcg.solver import partition
from ..direct_rows.measure import measure
from ..fit import stamp
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .lock import HERE,bind
from .search import FIELDS,TIMES,rotation


def uploads(rows,previous):
    lengths = []
    for i,(a,y) in enumerate(rows):
        # Hypothetical remote slot 7 for root zero. Only the constant-width owner field changes.
        _,v,_ = measure(i or 7,a[:,1:].astype("<f4"),y.astype("<f4"))
        if i:
            check(v==previous["owners"][i-1],"prior encoding")
        lengths.append((v["lengths"]["bitmap"],min(v["lengths"].values())))
    return lengths


def panel(key,rows,previous,center,old,index,models,trace):
    tick = perf_counter_ns()
    sizes = uploads(rows,previous)
    split = perf_counter_ns()
    integer = [prepare(a,y) for a,y in rows]
    end = perf_counter_ns()
    timing = dict(uploads=split-tick,integer=end-split,roots=[],
                  integer_bytes=[v.size() for v in integer],
                  retained_rows=sum(a.nbytes+y.nbytes for a,y in rows))
    roots = []
    for i in range(8):
        baseline = sum(q[0] for j,q in enumerate(sizes) if i!=j)
        cap = sum(q[1] for j,q in enumerate(sizes) if i!=j)
        if i==0:
            check(cap==previous["cap"] and baseline==previous["total"]["bitmap"],"old cap")
        result,clock = rotation(rows[i:]+rows[:i],integer[i:]+integer[:i],cap,index+i,center,
                                models,key+"_"+str(i),trace,None if i else old)
        result.update(old=baseline)
        roots.append(result)
        timing["roots"].append(clock)
    return dict(sizes=sizes,roots=roots),timing


def fit(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    source,prior,reference,costs,base,old = bind(relay,reduction,compact,teacher,stack,direct,pcg,line)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter_ns()
    models,panels,timing,trace = {},{},{},{}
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
                previous = base[key+"_a8"],base[key+"_"+PRIMARY],old[key]["variants"][PRIMARY]
                panels[key],timing[key] = panel(key,local,costs["panels"][key],reference[key+"_center"],
                                                previous,len(panels),models,trace)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"roots.npz",**models)
    elapsed = dict(total=perf_counter_ns()-start,panels=timing,fields=TIMES)
    (folder/"fit.json").write_text(json.dumps(elapsed,sort_keys=True,separators=(",",":")))
    (folder/"trace.json").write_text(json.dumps(trace,sort_keys=True,separators=(",",":")))
    return dict(source=source,stamp=stamp(models),fields=FIELDS,panels=panels,trace=root(trace))


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
