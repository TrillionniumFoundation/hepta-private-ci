"""Restore the archived two-layer comparison, retaining its trained weights in memory."""
import os
for var in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[var] = "1"
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT/"debt_put"),str(ROOT)]
import arc
import numpy as np
from threadpoolctl import threadpool_limits


MODES = ("arc","tangent","leak")
SEEDS = (13,41,97)
DOMAINS = ("audio","digits")


def datasets():
    sets = {k:arc.load_data(k,ROOT.parent/"audio") for k in DOMAINS}
    for k,panels in sets.items():
        if k=="audio":
            groups = [set(ids.tolist()) for _,_,ids in panels]
            if len(set.union(*groups))!=20 or list(map(len,groups))!=[4,4,12]:
                raise ValueError("speaker split")
    return sets


def train(mode,seed,sets):
    """Use the exact archived training loop. Capture the model initialized in fit."""
    init = arc.init
    state = []
    def capture(*args,**kwargs):
        p = init(*args,**kwargs)
        state.append(p)
        return p
    with patch.object(arc,"init",capture):
        row = arc.fit(mode,seed,sets)
    if len(state)!=1:
        raise ValueError("unexpected init count")
    check(row)
    return state[0]


def check(row):
    mode = row["mode"]
    archived = json.loads((ROOT/"debt_put"/f"stack_{mode}.json").read_text())
    ref = next(r for r in archived if r["seed"]==row["seed"])
    if row["params"]!=ref["params"] or ref["params"]!=1786:
        raise ValueError("parameter count")
    for k in DOMAINS:
        if row[k]["correct"]!=ref[k]["correct"]:
            raise ValueError(f"clean masks changed {mode}, {row['seed']}, {k}")
        np.testing.assert_allclose(row[k]["ce"],ref[k]["ce"],atol=1e-9,rtol=0)


def digest(p):
    return sha256(b"".join(np.ascontiguousarray(p[k],dtype="<f8").tobytes()
                           for k in sorted(p))).hexdigest()


def restore(mode,seed,sets):
    path = HERE/f"local_{mode}_{seed}.npz"
    if path.exists():
        with np.load(path,allow_pickle=False) as z:
            p = {k:z[k] for k in z.files}
    else:
        p = train(mode,seed,sets)
    for a in p.values():
        a.flags.writeable=False
    row = dict(mode=mode,seed=seed,params=sum(a.size for a in p.values()))
    for domain in DOMAINS:
        x,y,g = sets[domain][2]
        z = arc.network(p,domain,x,mode)[0]
        row[domain] = arc.metrics(z,y,g)
    check(row)
    return p


if __name__=="__main__":
    with threadpool_limits(limits=1):
        data = datasets()
        for mode in sys.argv[1:] or MODES:
            for seed in SEEDS:
                p = restore(mode,seed,data)
                np.savez(HERE/f"local_{mode}_{seed}.npz",**p)
                print(mode,seed,digest(p)[:12],flush=True)
