"""Replay all five metrics at eight aggregating owners with paid status traffic."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS,root
from ..direct_line.dyadic import prepare
from ..direct_pcg.solver import partition
from ..fit import stamp
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .bound import contract
from .lock import HERE,bind
from .search import FIELDS,TIMES,rotation


def panel(key,rows,index,center,old,base,prior,models,trace):
    start = perf_counter_ns()
    integer = [prepare(a,y) for a,y in rows]
    for v in integer:
        contract(v)
    timing = dict(integer=perf_counter_ns()-start,roots=[])
    results = []
    for i,ref in enumerate(old["roots"]):
        cap = ref["plan"]["cap"]
        values,clocks = rotation(rows[i:]+rows[:i],integer[i:]+integer[:i],cap,index+i,center,
                                 key+"_"+str(i),base,prior,models,trace)
        check(values["plan"]["prior"]["rounds"]==ref["plan"]["rounds"],"schedule")
        results.append(values)
        timing["roots"].append(clocks)
    return results,timing


def fit(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,roots,folder):
    source,prior,center,_,base,previous,frozen = bind(
        relay,reduction,compact,teacher,stack,direct,pcg,line,roots)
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
                panels[key],timing[key] = panel(key,partition(x,y,ids),len(panels),center[key+"_center"],
                                                frozen["panels"][key],base,previous,models,trace)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"envelope.npz",**models)
    elapsed = dict(total=perf_counter_ns()-start,panels=timing,fields=TIMES)
    (folder/"fit.json").write_text(json.dumps(elapsed,sort_keys=True,separators=(",",":")))
    (folder/"trace.json").write_text(json.dumps(trace,sort_keys=True,separators=(",",":")))
    return dict(source=source,stamp=stamp(models),fields=FIELDS,panels=panels,trace=root(trace))


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
