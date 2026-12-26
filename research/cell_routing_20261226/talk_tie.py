"""Canonical integer decisions for the constant-only kernel with a neutral prior."""
import json
from pathlib import Path
import sys

import numpy as np

from prefix import require
from talk_eval import panel,score
from talk_stream import Incremental,SEED,spread


def exact_stream(y,g,order):
    model = Incremental()
    n = pos = disagreements = bad_update = bad_ref = tie_rows = 0
    canonical = np.empty(len(y),bool)
    yhalf = np.full(len(y),.5)
    labels = []
    maximum = 0.
    for key in order:
        b = np.flatnonzero(g==key)
        z = np.full((len(b),n),.25)
        before = yhalf[b]
        live = model.predict(z,before)
        direct = before if not n else before+z@np.linalg.solve(
            np.eye(n)+np.full((n,n),.25),np.array(labels)-.5)
        integer = 2*pos-n
        canonical[b] = integer>=0
        value = .5+integer/(2*(n+4))
        diff = max(float(np.max(abs(live-value))),float(np.max(abs(direct-value))))
        maximum = max(diff,maximum)
        if integer==0:
            tie_rows += len(b)
        else:
            require(np.all((live>=.5)==canonical[b]) and np.all((direct>=.5)==canonical[b]),"nontie")
        bad_update += int(((live>=.5)!=canonical[b]).sum())
        bad_ref += int(((direct>=.5)!=canonical[b]).sum())
        disagreements += int(((live>=.5)!=(direct>=.5)).sum())
        model.release(z,np.full((len(b),len(b)),.25),before,y[b])
        labels.extend(y[b].tolist())
        pos += int(y[b].sum())
        n += len(b)
    return dict(score=score(canonical,y,g),disagreements=disagreements,
                wrong_recursive=bad_update,wrong_batch=bad_ref,tie_rows=tie_rows,peak=maximum)


def main(root):
    _,y,g,_ = panel(root,False)
    rng = np.random.default_rng(SEED)
    ids = np.arange(g.max()+1)
    cases = [exact_stream(y,g,rng.permutation(ids)) for _ in range(128)]
    sums = {k:sum(row[k] for row in cases) for k in ("disagreements","wrong_recursive","wrong_batch","tie_rows")}
    sums["peak"] = max(row["peak"] for row in cases)
    sums["corrected"] = {key:spread([row["score"][i] for row in cases])
                          for i,key in enumerate(("false_call","miss","balanced","perfect"))}
    print(json.dumps(sums,indent=2,sort_keys=True))


if __name__=="__main__":
    main(Path(sys.argv[1]))
