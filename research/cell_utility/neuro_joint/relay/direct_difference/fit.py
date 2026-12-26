"""Rotate eight roots and compare gradient differences against prior secants."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS,root
from ..direct_line.dyadic import prepare
from ..direct_pcg.solver import partition
from ..direct_roots.fit import uploads
from ..fit import stamp
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .audit import FIELDS as AUDIT
from .lock import HERE,bind
from .difference import METHODS
from .search import FIELDS,TIMES,rotation


def summary(observed,name):
    flat = [v for k,rows in observed.items() if k.endswith("_"+name) for v in rows]
    data = {}
    for key,values in zip(AUDIT,zip(*flat,strict=True),strict=True):
        usable = [v for v in values if v is not None]
        data[key] = dict(n=len(usable),median=float(np.median(usable)) if usable else None,
                         minimum=min(usable,default=None),maximum=max(usable,default=None))
    return dict(terms=len(flat),rejected=sum(r[4] for r in flat),clipped=sum(r[3]>0 for r in flat),
                coordinates=sum(r[3] for r in flat),metrics=data)


def fit(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,roots,secant,folder):
    source,prior,reference,costs,old,expected,frozen = bind(
        relay,reduction,compact,teacher,stack,direct,pcg,line,roots,secant)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter_ns()
    models,panels,timing,trace,observed = {},{},{},{},{}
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
                local = partition(*train[arm],ids)
                center = reference[key+"_center"]
                previous = frozen["panels"][key]
                tick = perf_counter_ns()
                sizes = uploads(local,costs["panels"][key])
                split = perf_counter_ns()
                integer = [prepare(a,y) for a,y in local]
                end = perf_counter_ns()
                timing[key] = dict(uploads=split-tick,integer=end-split,roots=[])
                results = []
                for i,item in enumerate(previous["roots"]):
                    cap = sum(q[1] for j,q in enumerate(sizes) if i!=j)
                    baseline = sum(q[0] for j,q in enumerate(sizes) if i!=j)
                    check(baseline==item["old"],"prior cap")
                    result,times = rotation(local[i:]+local[:i],integer[i:]+integer[:i],cap,
                                             len(panels)+i,center,models,key+"_"+str(i),trace,
                                             item,old,expected,observed)
                    result["old"] = baseline
                    results.append(result)
                    timing[key]["roots"].append(times)
                panels[key] = dict(roots=results)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"difference.npz",**models)
    logs = dict(steps=trace,observed=observed)
    (folder/"trace.json").write_text(json.dumps(logs,sort_keys=True,separators=(",",":"),allow_nan=False))
    summaries = {name:summary(observed,name) for name in METHODS[1:]}
    elapsed = dict(total=perf_counter_ns()-start,panels=timing,fields=TIMES)
    (folder/"fit.json").write_text(json.dumps(elapsed,sort_keys=True,separators=(",",":")))
    return dict(source=source,stamp=stamp(models),fields=FIELDS,panels=panels,trace=root(logs),
                diagnostics=summaries)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
