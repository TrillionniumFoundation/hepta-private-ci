"""Prepare all eight-source subset heads and double-counted source-zero controls."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..native_edit.update import mixed_moment
from ..reduction.fit import extract
from ..reduction.edit.adapt import apply,assignment
from ..reduction.edit.compact.update import estimate
from .game import REPLICATE
from .lock import HERE,freeze


def solve_all(moments):
    out = np.zeros((241,512))
    for mask in np.unique(REPLICATE):
        if not mask:
            continue
        total = np.zeros((241,241)),np.zeros(241)
        for i in range(9):
            if mask&(1<<i):
                apply(total,moments[i%8],1)
        out[:,mask] = estimate(total)
    return out[:,REPLICATE]


def train(repo,relay,reduction,compact,native,folder):
    source,base,saved,constants,prior = freeze(relay,reduction,compact,native)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter()
    data = load(repo,"train")
    check(data.meta==base["inputs"] and len(data.histories)==len(data.half) and
          np.array_equal(saved["histories"],data.histories),"training overlap")
    groups = assignment(data)
    core = Native()
    clock = dict(read_compile=perf_counter()-start)
    archive = {}
    for seed in SEEDS:
        s = str(seed)
        start = perf_counter()
        p = {k:np.ascontiguousarray(v,float) for k,v in extract(saved,seed,"mlp").items()}
        moments = []
        for g in groups:
            z,q = core.features(data.x[g],p,constants[s+"_limits"])
            moments.append(mixed_moment(z,data.y[g]-q))
        beta = solve_all(moments)
        for tag,mask in (("half",15),("complete",255),("rebuilt",247)):
            check(np.array_equal(beta[:,mask],prior[s+"_mixed_"+tag]),"coefficient drift")
        archive[s] = beta
        clock[s] = perf_counter()-start
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"heads.npz",**archive)
    (folder/"train.json").write_text(json.dumps(clock,sort_keys=True,indent=1))
    return dict(source=source,stamp=stamp(archive),groups=[len(g) for g in groups],
                unique_masks=len(np.unique(REPLICATE)),columns=len(REPLICATE),inputs=data.meta)


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),sort_keys=True,indent=1))
