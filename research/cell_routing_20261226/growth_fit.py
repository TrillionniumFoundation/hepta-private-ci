"""Freeze induced lookup tables, exact kernel and neural alternatives without evaluating."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from grow_routes import bp,fit_tables,joint
from growth_world import active,passive,CASES,Laboratory,stream
from prefix import HERE,require

SIZES = ("p16","p43","p96","probe")
FULL = ("p43","probe")
METHODS = ("pair","table","compiled","kernel","bp")


def signature(arrays):
    buf = sha256()
    for k,v in sorted(arrays.items()):
        buf.update((k+"|"+str(v.dtype)+"|"+str(v.shape)+"\n").encode())
        buf.update(v.tobytes())
    return buf.hexdigest()


def one_case(j,changed):
    world = Laboratory(j,changed)
    models, elapsed = {},[]
    for c in range(6):
        ask = world.response(c)
        full_x,full_y = passive(j,c,ask)
        for mode in SIZES:
            if mode=="probe":
                x,y = active(ask)
            else:
                k = int(mode[1:])
                x,y = full_x[:k],full_y[:k]
            tick = clock()
            params = fit_tables(x,y)
            middle = clock()
            if mode in FULL:
                params["x"] = x
                params["dual"] = np.linalg.solve(joint(x,x)+np.eye(len(x)),np.eye(4)[y])
                later = clock()
                params["u"],params["v"] = bp(x,y,stream(j,c,7))
                finish = clock()
                elapsed.append([mode,c,middle-tick,later-middle,finish-later])
            for name,v in params.items():
                models[f"{mode}/{c}/{name}"] = v
    return models, elapsed


def fit(folder,registry,times):
    folder.mkdir(exist_ok=False)
    record = {"code":{f:sha256((HERE/f).read_bytes()).hexdigest() for f in
                      ("GROWTH_PLAN.md","growth_world.py","workflow_world.py","grow_routes.py",
                       "growth_fit.py","growth_eval.py")}}
    timings = {}
    for j in range(CASES):
        matched = []
        for changed in (False,True):
            key = f"{j}_{int(changed)}"
            models,elapsed = one_case(j,changed)
            matched.append(signature({k:v for k,v in models.items() if k.startswith("probe/")}))
            np.savez_compressed(folder/(key+".npz"),**models)
            record[key] = signature(models)
            timings[key] = elapsed
        require(matched[0]==matched[1],"identical intervention data must yield identical fits")
    for target,obj in ((registry,record),(times,timings)):
        with target.open("x") as f:
            print(json.dumps(obj,sort_keys=True,separators=(",",":")),file=f)


if __name__=="__main__":
    fit(*(Path(p) for p in sys.argv[1:]))
