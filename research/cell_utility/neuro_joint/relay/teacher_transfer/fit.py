"""Read only the training portion after checking the common task roster."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..native_edit.update import mixed_moment
from ..reduction.edit.compact.update import estimate
from ..reduction.fit import extract
from ..reduction.range.codecs import contract
from .lock import HERE,freeze
from .streams import TEACHERS,donors,histories,inventory,matched


def params(saved,constants,seed):
    p = {k:np.ascontiguousarray(v,float) for k,v in extract(saved,seed,"mlp").items()}
    return p,constants[str(seed)+"_limits"]


def update(core,x,y,p,hi):
    contract(x)
    start = perf_counter_ns()
    z,q = core.features(x,p,hi)
    split = perf_counter_ns()
    beta = estimate(mixed_moment(z,y-q))
    end = perf_counter_ns()
    controls = np.array([(y-q).sum()/(len(y)+4),y.astype(float).mean()])
    check(np.isfinite(beta).all() and np.isfinite(controls).all(),"model")
    return beta,controls,dict(features=split-start,update=end-split)


def fit(archive,relay,reduction,compact,folder):
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    source,_,saved,constants = freeze(relay,reduction,compact)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter_ns()
    core = Native()
    stages = dict(compile=perf_counter_ns()-start)
    timing,states,panels,inventory_log = {},{},{},{}
    for domain in DOMAINS:
        tick = perf_counter_ns()
        rows,roster,audit = inventory(archive,domain,True)
        stages[domain] = perf_counter_ns()-tick
        inventory_log[domain] = dict(roster=roster,audit=audit)
        for teacher in TEACHERS:
            states[domain+"_"+teacher+"_history"] = histories(rows[teacher])
        for target in TEACHERS:
            panel = domain+"_"+target
            left,right = donors(target)
            training,meta = matched(rows[left],rows[right])
            panels[panel] = dict(donors=[left,right],training=meta,
                                projection_bytes_per_seed_arm=35*meta["rows"])
            for seed in SEEDS:
                p,hi = params(saved,constants,seed)
                for arm,(x,y) in training.items():
                    name = f"{panel}_{seed}_{arm}"
                    beta,controls,timing[name] = update(core,x,y,p,hi)
                    states[name+"_beta"] = beta
                    states[name+"_controls"] = controls
    signature = stamp(states)
    np.savez(folder/"updates.npz",**states)
    stages["total"] = perf_counter_ns()-start
    record = dict(stages=stages,arms=timing)
    (folder/"train.json").write_text(json.dumps(record,sort_keys=True,indent=1))
    return dict(source=source,stamp=signature,panels=panels,inventory=inventory_log)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
