"""Check an independent accumulation layout, solve and delete-last-block check."""
import json
from pathlib import Path
import sys
import time

import numpy as np

from prefix import root
from ...dialogue import events
from ...recursive.fit import require,quant
from .inputs import batch,matrix,signed,VIEWS,N
from .fit import HERE


def solve(h,b,ix):
    a = h[np.ix_(ix,ix)]
    a.flat[::len(a)+1] += 4.
    y = b[ix]
    w = np.linalg.solve(a,y)
    norm = float(np.linalg.norm(a@w-y))
    require(norm<1e-7,"independent solve")
    return dict(weights=root(quant(w).tolist()),residual=norm)


def reconstruct(repo):
    start = time.perf_counter()
    h = np.zeros((N,N))
    b = np.zeros((N,2))
    files = {}
    readings = [0.]*3
    try:
        for i,(name,sha,items) in enumerate(events.data(repo,"train")):
            tick = time.perf_counter()
            views,y,g,_ = batch(items)
            x = matrix(views)
            design = time.perf_counter()
            r = x.T@np.eye(2)[y]
            m = (x.T@x).toarray()
            formed = time.perf_counter()
            h += m
            b += r
            readings[0] += design-tick
            readings[1] += formed-design
            readings[2] += time.perf_counter()-formed
            files[name] = sha
            if i==126:
                keep = m,r
            if i%16==15:
                print(i+1,flush=True,file=sys.stderr)
            del m,x
        require(files==json.loads((HERE.parents[1]/"dialogue/frozen.json").read_bytes())["files"],
                "training data")
        train = time.perf_counter()
        heads = {name:solve(h,b,ix) for name,ix in VIEWS.items()}
        full = time.perf_counter()
        h -= keep[0]
        b -= keep[1]
        restored = solve(h,b,VIEWS["cross"])
        end = time.perf_counter()
        return dict(heads=heads,restored=restored,gram_bytes=h.nbytes,seconds=dict(
            accumulated=train-start,design=readings[0],moments=readings[1],addition=readings[2],
            four_readouts=full-train,withdrawal=end-full))
    finally:
        signed.cache_clear()


if __name__=="__main__":
    print(json.dumps(reconstruct(Path(sys.argv[1])),indent=2,sort_keys=True))
