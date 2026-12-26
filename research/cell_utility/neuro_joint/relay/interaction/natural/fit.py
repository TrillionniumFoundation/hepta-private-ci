"""No test inputs until the architecture and B models have been locked."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ...corpus import load
from ...fit import stamp
from ...model import check
from ..probes import projection
from .search import direct,masks,moments,project,screen
from .wire import orient


HERE = Path(__file__).parent


def signatures():
    files = ("PLAN.md","fit.py","wire.py","search.py","scoring.py","../frozen.json",
             "../probes.py","../contrasts.py","../../corpus.py","../../scoring.py",
             "../../selection/scoring.py")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def train(repo,folder):
    start = perf_counter()
    prior = json.loads((HERE.parent/"frozen.json").read_text())
    data = load(repo,"train")
    check(prior["corpus"]==data.meta,"changed corpus")
    elapsed = dict(read=perf_counter()-start)
    start = perf_counter()
    pick,order,choice = screen(data)
    elapsed["search"] = perf_counter()-start
    print(pick,file=sys.stderr,flush=True)
    groups = masks(pick,order,prior["chosen"]["selected"])
    start = perf_counter()
    idx = data.rows(1)
    basis = projection(data,idx)
    check(all(np.array_equal(p,q) for p,q in zip(basis,project(data.x[idx],data.y[idx]),strict=True)),
          "fold projection discrepancy")
    gram = moments(data,idx,basis,False)
    weights = dict(histories=data.histories,local=basis[0],offset=basis[1])
    record = {}
    for name,mask in groups.items():
        weights[name],error = direct(gram,mask)
        edges,stats = orient(mask)
        record[name] = dict(edges=edges,residual=error,parameters=321+16*len(edges),
                            traffic=16*len(edges),**stats)
    elapsed["refit"] = perf_counter()-start
    elapsed["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"models.npz",**weights)
    (folder/"train.json").write_text(json.dumps(elapsed,sort_keys=True,indent=1))
    return dict(inputs=data.meta,selection=choice,program=signatures(),graphs=record,stamp=stamp(weights))


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
