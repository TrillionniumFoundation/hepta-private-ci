"""Exact ridge objective on visible prefixes. Only aggregate checks leave this run."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve

from prefix import Q,root
from ...dialogue import events
from ...recursive.fit import require,quant
from .inputs import batch,matrix,signed,VIEWS,N

HERE = Path(__file__).resolve().parent


def solve_one(h,b,ix):
    a = h[np.ix_(ix,ix)]
    a.flat[::len(a)+1] += 4
    rhs = b[ix]
    w = solve(a,rhs,assume_a="pos",overwrite_a=False,check_finite=True)
    error = np.linalg.norm(a@w-rhs)
    require(error<1e-7,"residual")
    q = quant(w)
    return q,dict(width=len(ix)-1,weights=root(q.tolist()),residual=float(error),
                  q24_residual=float(np.linalg.norm(a@(q/Q)-rhs)),
                  max_weight_ticks=int(np.abs(q).max()))


def accumulate(h,b,moment,pairs,weight):
    h[moment.row,moment.col] += weight*moment.data
    b += weight*pairs


def fit(repo):
    inputs = json.loads((HERE.parents[1]/"dialogue/frozen.json").read_bytes())
    h,b = np.zeros((N,N)),np.zeros((N,2))
    count = calls = total = 0
    files = {}
    try:
        for name,sha,items in events.data(repo,"train"):
            views,y,g,_ = batch(items)
            x = matrix(views)
            labels = np.eye(2)[y]
            m = (x.T@x).tocoo()
            if not m.has_canonical_format:
                m.sum_duplicates()
            r = x.T@labels
            if not files:
                # Independent dense float64 check on observed columns in a fixed prefix.
                sub = x[:100,:]
                cols = np.unique(sub.indices)[:256]
                dense = sub[:,cols].toarray()
                check = float(np.max(np.abs(dense.T@dense-(sub.T@sub).tocsr()[cols][:,cols].toarray())))
                require(check<1e-10,"sparse gram")
            if name=="dialogues_127.json":
                reference,subset = solve_one(h,b,VIEWS["cross"])
                removed = len(y)
            accumulate(h,b,m,r,1.)
            files[name] = sha
            total += len(items)
            count += len(y)
            calls += int(y.sum())
        require(files==inputs["files"] and count==164982 and calls==50623,"inputs")
        heads,meta = {},{}
        for kind,ix in VIEWS.items():
            heads[kind],meta[kind] = solve_one(h,b,ix)
        accumulate(h,b,m,r,-1.)
        restored,again = solve_one(h,b,VIEWS["cross"])
        delta = int(np.abs(reference-restored).max())
        require(delta==0,"withdrawn weight drift")
        return heads,dict(training=root(inputs),count=count,calls=calls,dialogues=total,
            compared_dense_error=check,heads=meta,removed=removed,restore=again,
            retained=subset,withdrawal_ticks=delta,definition={name:hashlib.sha256(
                (HERE/name).read_bytes()).hexdigest() for name in ("PLAN.md","fit.py","inputs.py")})
    finally:
        signed.cache_clear()


if __name__=="__main__":
    print(json.dumps(fit(Path(sys.argv[1]))[-1],indent=2,sort_keys=True,allow_nan=False))
