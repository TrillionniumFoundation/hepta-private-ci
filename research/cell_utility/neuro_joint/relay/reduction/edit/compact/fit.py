"""Freeze all reset runs separately from schedule-dependent timing measurements."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ....corpus import load
from ....fit import SEEDS,stamp
from ....model import check
from ...fit import extract
from ..adapt import assignment
from ..fit import inputs,program
from .update import ARMS,execute


HERE = Path(__file__).parent


def signature():
    old = json.loads((HERE.parent/"frozen.json").read_text())
    check(old["program"]==program(),"old fit")
    names = ("PLAN.md","fit.py","update.py","scoring.py","../frozen.json","../results.json")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}


def previous_fit(folder):
    old = json.loads((HERE.parent/"frozen.json").read_text())
    with np.load(Path(folder)/"updates.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==old["stamp"],"old weights")
    return archive


def train(repo,relay,reduction,edit,folder):
    start = perf_counter()
    previous = previous_fit(edit)
    original,saved,constants = inputs(relay,reduction)
    data = load(repo,"train")
    check(data.meta==original["inputs"] and np.array_equal(saved["histories"],data.histories),"corpus")
    groups = assignment(data)
    rng = np.random.default_rng(2412891)
    clock = dict(read=perf_counter()-start)
    archive,order = {},{}
    for seed in SEEDS:
        key = str(seed)
        p = {k:v.astype(float) for k,v in extract(saved,seed,"mlp").items()}
        hi = constants[f"{key}_limits"]
        clock[key],order[key] = [],[]
        for rep in range(3):
            results = {}
            plan = rng.permutation(ARMS).tolist()
            order[key].append(plan)
            for mode in plan:
                states,results[mode] = execute(data,groups,p,hi,mode)
                for stage,state in states.items():
                    base = f"{key}_{mode}_{stage}"
                    payload = ({base+"_"+k:v for k,v in state.items()} if isinstance(state,dict)
                               else {base:state})
                    for name,v in payload.items():
                        if name in archive:
                            check(np.array_equal(archive[name],v),"repeat drift")
                        else:
                            archive[name] = v
                        if mode=="full":
                            check(np.array_equal(previous[name],v),"changed BP")
                        if mode=="paired":
                            check(np.max(abs(previous[name.replace("_paired_","_pair_")]-v))<1e-8,
                                  "old coefficients")
            clock[key].append(results)
            print(seed,rep,file=sys.stderr,flush=True)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"updates.npz",**archive)
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"train.json").write_text(json.dumps(clock,sort_keys=True,indent=1))
    return dict(program=signature(),order=order,stamp=stamp(archive),inputs=data.meta)


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
