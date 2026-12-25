"""Use A for label-free diagnostics, B for natural conditional probes."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import SEEDS, signature, stamp
from ..graph import BASE,ring
from ..model import check
from .contrasts import REACH,choose,pair_probe,summarize
from .probes import fit


HERE = Path(__file__).parent


def signatures():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in
            ("PLAN.md","contrasts.py","probes.py","fit.py")}


def checkpoints(folder):
    old = json.loads((HERE.parent/"frozen.json").read_text())
    check(old["files"]==signature(),"older program changed")
    with np.load(Path(folder)/"scratch.npz",allow_pickle=False) as f:
        saved = {k:f[k] for k in f.files}
    check(stamp(saved)==old["archive"],"bad original fit")
    models = []
    for arm in ("mlp","numeric"):
        for seed in SEEDS:
            key = f"{seed}_{arm}_"
            p = {k[len(key):]:v for k,v in saved.items() if k.startswith(key)}
            check(stamp(p)==old["trained"][str(seed)]["refit"][arm]["weights"],"state mismatch")
            models.append(({k:v.astype(float) for k,v in p.items()},
                           None if arm=="mlp" else ring(BASE)))
    return old,saved["histories"],models


def train(repo,relay,folder):
    t = perf_counter()
    old,histories,models = checkpoints(relay)
    data = load(repo,"train")
    check(data.meta==old["inputs"] and np.array_equal(data.histories,histories),"corpus changed")
    times = dict(read=perf_counter()-t)
    t = perf_counter()
    diagnostics = pair_probe(data,data.half==0,0,models)
    picked = choose(diagnostics["aligned"])
    times["interventions"] = perf_counter()-t
    print(picked,file=sys.stderr,flush=True)
    t = perf_counter()
    for report in diagnostics.values():
        report["bounds"] = summarize(report,picked)
    weights,logs = fit(data,data.rows(1),picked)
    times["probes"] = perf_counter()-t
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"heads.npz",**weights)
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"train.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(previous=old["archive"],corpus=data.meta,conditions=diagnostics,chosen=picked,
                orders=len(REACH),masks=len(set(map(tuple,REACH))),probes=logs,program=signatures(),
                stamp=stamp(weights))


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
