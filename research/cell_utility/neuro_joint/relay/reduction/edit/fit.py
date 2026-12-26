"""Post-edit frozen B models using A feedback only."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ...corpus import load
from ...fit import SEEDS,stamp
from ...model import check
from ..fit import extract,original,signatures as prior_program
from .adapt import LEDGER,GD,assignment,run


HERE = Path(__file__).parent


def program():
    names = ("PLAN.md","adapt.py","fit.py","scoring.py","../frozen.json","../results.json")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}


def inputs(relay,previous):
    old,saved = original(relay)
    lock = json.loads((HERE.parent/"frozen.json").read_text())
    check(prior_program()==lock["program"] and lock["previous"]==old["archive"],"deployment drift")
    with np.load(Path(previous)/"fits.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==lock["stamp"],"wrong scales")
    return old,saved,archive


def train(repo,relay,previous,folder):
    start = perf_counter()
    frozen,saved,constants = inputs(relay,previous)
    data = load(repo,"train")
    check(data.meta==frozen["inputs"] and np.array_equal(saved["histories"],data.histories),"data")
    groups = assignment(data)
    counts = [dict(steps=len(rows),dialogues=len(np.unique(data.ids[rows]))) for rows in groups]
    clock = dict(read=perf_counter()-start)
    archive,meta = {},{}
    for seed in SEEDS:
        p = {k:v.astype(float) for k,v in extract(saved,seed,"mlp").items()}
        hi = constants[f"{seed}_limits"]
        clock[str(seed)] = {}
        for mode in (*LEDGER,*GD):
            states,cost,usage = run(data,groups,p,hi,mode)
            clock[str(seed)][mode] = cost
            if mode in meta:
                check(usage==meta[mode],"usage drift")
            else:
                meta[mode] = usage
            for stage,x in states.items():
                name = f"{seed}_{mode}_{stage}"
                if isinstance(x,dict):
                    archive.update({name+"_"+k:v for k,v in x.items()})
                else:
                    archive[name] = x
        print(seed,file=sys.stderr,flush=True)
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"updates.npz",**archive)
    (folder/"train.json").write_text(json.dumps(clock,indent=1,sort_keys=True))
    return dict(program=program(),stamp=stamp(archive),costs=meta,groups=counts,inputs=data.meta)


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
