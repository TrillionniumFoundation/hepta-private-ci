"""Independent direct positive-part sum at every breakpoint, with no cumulative mass scan."""
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np

from strong_effect import PLANS,UNIT
from scale_audit import check


def digest(x):
    return sha256(x).hexdigest()


def encode(x):
    return (json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False)+"\n").encode()


def cross(args):
    folder,law,j,name = args
    line = json.loads((folder/"complete").read_bytes())
    child,cap,den,_ = PLANS[name]
    knots = {-UNIT,cap}
    width = 2 if name=="pooled" else 1
    pairs = []
    i = 0
    stamps = []
    batches = []
    for stage in line["prefixes"]:
        n = stage["pairs"]
        while len(pairs)<n:
            b = json.loads(gzip.decompress((folder/f"subset{i:04d}.gz").read_bytes()))
            check(b["batch"]==i and digest(encode(b["rows"]))==b["projection"])
            batches.append([i,b["sha"],b["projection"]])
            for record in b["rows"]:
                obs = record[law] if width==2 else [record[law][j]]
                pts = [pt for row in obs for pt in row[3]]
                knots.update(t for t,w in pts)
                pairs.append((sum(v[0] for v in obs)//(5*width),sum(v[1] for v in obs)//(8*width),
                              sum(v[2][width-1] for v in obs),pts))
            i += 1
        check(n==len(pairs) and digest(encode(batches))==stage["batch_digest"])
        cuts = np.array(sorted(knots),dtype=np.int64)
        check(cuts[0]==-UNIT and cuts[-1]==cap)
        size = 2+len(cuts)
        total = np.zeros(size,np.int64)
        # Each term is calculated from atom masses at the given point.
        for k in range(0,n,391):
            part = pairs[k:k+391]
            m = len(part)
            y = np.empty((m,size),np.int64)
            y[:,0] = [r[0] for r in part]
            y[:,1] = [r[1] for r in part]
            level = y[:,2:]
            level[:] = -np.asarray([r[2] for r in part],np.int64)[:,None]
            for pos in range(max(len(r[3]) for r in part)):
                atoms = np.array([r[3][pos] if pos<len(r[3]) else (-UNIT,0) for r in part],np.int64)
                level += atoms[:,1,None]*np.maximum(0,atoms[:,0,None]-cuts)
            level *= 20
            level += (cuts-child)*(UNIT*width)
            level //= UNIT*width*den
            check(y.min()>=-90000000)
            x = np.minimum(y,UNIT)
            log = x+(-(x*x))//np.where(x<0,2*(UNIT+x),2*UNIT)
            total += log.sum(axis=0)
        index = int(np.argmin(total[2:]))
        out = dict(child=child,knots=len(cuts),worst_parent=int(cuts[index]),
                   log_lower=[int(total[k]) for k in (0,1,index+2)],
                   vector_sha=digest(total.astype("<i8").tobytes()))
        out["passed"] = min(out["log_lower"])>=11*UNIT
        check(out==stage["cert"][law]["groups"][name])
        stamps.append([n,out["knots"],out["vector_sha"]])
    return name+"/"+law,stamps


if __name__=="__main__":
    todo = [(Path(sys.argv[1]),law,i,n) for law in ("independent","learned")
            for i,n in enumerate(("iid","ood","pooled"))]
    with ProcessPoolExecutor(max_workers=3,mp_context=multiprocessing.get_context("spawn")) as ex:
        result = dict(ex.map(cross,todo))
    print(json.dumps(dict(groups=result,evaluations=sum(n*(k+2) for v in result.values()
          for n,k,s in v)),sort_keys=True,indent=2))
