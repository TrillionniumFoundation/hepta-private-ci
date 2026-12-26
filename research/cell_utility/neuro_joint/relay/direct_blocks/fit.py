"""Measure recomputation, exact reuse, and one capped three-penalty path separately."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..direct_pcg.solver import partition
from ..direct_shards.fit import solve_model,stats
from ..fit import stamp
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .lock import HERE,bind
from .solver import METHODS,solve
from .wire import PATH,allocation


FIELDS = ("spent","rounds","iterations","stop","recurrence","residual",
          "objective","coefficients","distance","measured_gap")
TIMES = ("startup","factor","search","lift","validation","total")
MODES = ("fresh","cached","strict")


def audit(record,model,center,rows,penalty):
    q = model.astype(float)-center
    distance = float(np.linalg.norm(q))
    gap = float(penalty*(q@q)+sum(np.sum((a@q)**2) for a,_ in rows))
    check(gap<=record["objective"]+1e-10 and distance<=record["coefficients"]+1e-10,
          "certificate")
    record.update(distance=distance,measured_gap=gap)
    return [record[k] for k in FIELDS]


def path(rows,plan,params,mode,centers):
    strict = mode=="strict"
    if plan["cap"]<plan["path_minimum" if strict else "minimum"]:
        return None
    cache = None
    values,records,timing = [],[],[]
    for penalty in PATH:
        model,record,clock,cache = solve(rows,plan,*params,penalty,
                                         None if mode=="fresh" else cache,strict)
        values.append(model)
        records.append(audit(record,model,centers[penalty],rows,penalty))
        timing.append([clock[k] for k in TIMES])
    check(sum(v[0] for v in records)<=plan["cap"]*(1 if strict else len(PATH)),"path budget")
    return np.stack(values),records,timing,cache.root_bytes()


def integer_storage(rows):
    # Per-owner CPython object-size estimate, deduplicating references within each owner.
    from ..direct_pcg.certificate import prepare
    def size(item,known):
        if id(item) in known:
            return 0
        known.add(id(item))
        nested = sum(size(x,known) for x in item) if isinstance(item,(list,tuple)) else 0
        return sys.getsizeof(item)+nested
    return [size(prepare(a,y),set()) for a,y in rows]


def run(rows,cap,centers,index,name,key,controls,models):
    params = METHODS[name]
    plan = allocation(rows,cap,*params)
    states = {}
    elapsed = {}
    for i in range(len(MODES)):
        mode = MODES[(index+i)%len(MODES)]
        run_path = path(rows,plan,params,mode,centers)
        if run_path is not None:
            values,records,clock,retained = run_path
            states[mode] = (values,records,retained)
            elapsed[mode] = clock
    if "fresh" not in states:
        check(not states,"inconsistent feasibility")
        return dict(plan=plan),elapsed
    fresh,records,retained = states["fresh"]
    cached,checkpoints,again = states["cached"]
    check(fresh.tobytes()==cached.tobytes() and again==retained,"reuse")
    check(all(r[1:]==s[1:] and r[0]-s[0]==(plan["first"]-plan["again"] if i else 0)
              for i,(r,s) in enumerate(zip(records,checkpoints,strict=True))),"cache receipts")
    tag = key+"_"+name
    if not params[1]:
        check(fresh[0].tobytes()==controls[tag].tobytes(),"prior diagonal")
    models[tag+"_fresh"] = fresh
    result = dict(plan=plan,fresh=records,cached_bytes=[v[0] for v in checkpoints],root=retained)
    if "strict" in states:
        values,result["strict"],again = states["strict"]
        check(again==retained,"strict cache")
        models[tag+"_strict"] = values
    return result,elapsed


def fit(archive,relay,reduction,compact,teacher,stack,direct,pcg,folder):
    source,prior,reference,old,controls = bind(relay,reduction,compact,teacher,stack,direct,pcg)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter_ns()
    models,panels,timing = {},{},{}
    for domain in DOMAINS:
        rows,roster,audit_record = inventory(archive,domain,True)
        check(dict(roster=roster,audit=audit_record)==prior["inventory"][domain],"roster")
        for target in TEACHERS:
            panel = domain+"_"+target
            a,b = donors(target)
            train,meta = matched(rows[a],rows[b])
            check(meta==prior["panels"][panel]["training"],"matched rows")
            ids = task_ids(rows[a],rows[b],meta)
            for arm in ARMS:
                key = panel+"_"+arm
                x,y = train[arm]
                local = partition(x,y,ids)
                source_record = reference["panels"][key]
                check([len(v) for _,v in local]==source_record["owners"],"ownership")
                cap = source_record["bytes"]["raw"]
                tick = perf_counter_ns()
                gram = stats(x,y)
                split = perf_counter_ns()
                centers = {p:solve_model(gram,p)[0] for p in PATH}
                end = perf_counter_ns()
                check(np.array_equal(centers[4],old[key+"_center"]),"central model")
                models[key+"_center"] = np.stack(list(centers.values()))
                panels[key] = {}
                timing[key] = dict(moments=split-tick,central=end-split,
                                   integer_bytes=integer_storage(local))
                for i in range(len(METHODS)):
                    name = tuple(METHODS)[(i+len(panels))%len(METHODS)]
                    panels[key][name],timing[key][name] = run(
                        local,cap,centers,i+2*len(panels),name,key,controls,models)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"blocks.npz",**models)
    elapsed = dict(total=perf_counter_ns()-start,panels=timing,nanoseconds=TIMES)
    (folder/"fit.json").write_text(json.dumps(elapsed,sort_keys=True,separators=(",",":")))
    return dict(source=source,stamp=stamp(models),penalties=PATH,fields=FIELDS,panels=panels)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
