"""Identical nested training for both single teachers and two balanced mixtures."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS,root
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..teacher_transfer.fit import params
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .lock import HERE,freeze
from .select import FOLDS,task_ids,train


def fit(archive,relay,reduction,compact,teacher,folder):
    source,saved,constants,prior,data = freeze(relay,reduction,compact,teacher)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    start = perf_counter_ns()
    core = Native()
    clocks = dict(compile=perf_counter_ns()-start,projection={},match={},runs={})
    panels,models,details = {},{},{}
    for domain in DOMAINS:
        t = perf_counter_ns()
        rows,roster,audit = inventory(archive,domain,True)
        clocks["projection"][domain] = perf_counter_ns()-t
        check(dict(roster=roster,audit=audit)==prior["inventory"][domain],"projection")
        for target in TEACHERS:
            tick = perf_counter_ns()
            name = domain+"_"+target
            a,b = donors(target)
            training,meta = matched(rows[a],rows[b])
            check(meta==prior["panels"][name]["training"],"matched rows")
            ids = task_ids(rows[a],rows[b],meta)
            panels[name] = dict(tasks=roster["train"],rows=len(ids),counts=meta["calls"],
                                fold_rows=np.bincount(ids%FOLDS).tolist(),
                                fold_tasks=np.bincount(np.arange(roster["train"])%FOLDS).tolist(),
                                allocation=root(ids.tolist()))
            clocks["match"][name] = perf_counter_ns()-tick
            for i,seed in enumerate(SEEDS):
                p,hi = params(saved,constants,seed)
                for j in range(len(ARMS)):
                    arm = ARMS[(i+j+len(panels))%len(ARMS)]
                    key = f"{name}_{seed}_{arm}"
                    x,y = training[arm]
                    state,details[key],clocks["runs"][key] = train(core,x,y,ids,p,hi,data[key+"_beta"])
                    for field,value in state.items():
                        models[key+"_"+field] = value
    digest = stamp(models)
    np.savez(folder/"stack.npz",**models)
    clocks["total"] = perf_counter_ns()-start
    (folder/"train.json").write_text(json.dumps(clocks,sort_keys=True,indent=1))
    return dict(source=source,stamp=digest,panels=panels,runs=details)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
