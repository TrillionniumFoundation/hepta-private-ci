"""Compare all twelve encodings, starting points and preconditioner settings."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import stamp
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .lock import HERE,bind
from .solver import METHODS,partition,solve


def fit(archive,relay,reduction,compact,teacher,stack,direct,folder):
    source,prior,reference,old = bind(relay,reduction,compact,teacher,stack,direct)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter_ns()
    models,detail,clocks = {},{},{}
    for domain in DOMAINS:
        rows,roster,audit = inventory(archive,domain,True)
        check(dict(roster=roster,audit=audit)==prior["inventory"][domain],"roster")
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
                center = old[key+"_center"]
                detail[key],clocks[key] = {},{}
                for i in range(len(METHODS)):
                    name = tuple(METHODS)[(i+len(detail))%len(METHODS)]
                    model,metrics,timing = solve(local,cap,*METHODS[name])
                    # Offline evaluator only. Neither p nor center is requested by the search.
                    delta = model.astype(float)-center
                    distance = float(np.linalg.norm(delta))
                    gap = float(4.*(delta@delta)+sum(np.sum((v@delta)**2) for v,_ in local))
                    evidence = metrics["certificate"]
                    check(gap<=evidence["objective"]+1e-10 and
                          distance<=evidence["coefficients"]+1e-10,"certified radius")
                    metrics.update(distance=distance,measured_gap=gap)
                    models[key+"_"+name] = model
                    detail[key][name] = metrics
                    clocks[key][name] = timing
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"pcg.npz",**models)
    (folder/"fit.json").write_text(json.dumps(dict(total=perf_counter_ns()-start,panels=clocks),
                                            sort_keys=True,indent=1))
    return dict(source=source,stamp=stamp(models),panels=detail)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
