"""Single-thread learning and direct subtraction, with a separately timed clean rebuild."""
import json
import os
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import SEEDS,stamp
from ..model import check
from ..reduction.fit import extract
from ..reduction.tree import parts
from ..reduction.edit.adapt import apply,assignment
from ..reduction.edit.compact.update import features,moment,pack
from .lock import bind
from .native import HERE,Native
from .update import ARMS,execute


def packet_diff(native,x,p,hi):
    step = np.ascontiguousarray(hi/127.)
    _,raw = native.emit(x,p["w"],step)
    values = parts(x.astype(float),p)[1]
    old = np.column_stack([np.frombuffer(pack(values[i],scale),np.int8).reshape(-1,5)
                           for i,scale in enumerate(step,1)])
    return int(np.count_nonzero(old.ravel()!=np.frombuffer(raw,np.int8)))


def residual(pair,ref,v):
    upper,b = pair
    a = upper+np.triu(upper,1).T
    a.flat[::len(a)+1] += 4.
    residual_norm = float(np.linalg.norm(a@v-b))
    ref_norm = float(np.linalg.norm(a@ref-b))
    difference = float(np.linalg.norm(v-ref))
    bound = (residual_norm+ref_norm)/4
    check(difference<=bound+1e-9 and np.isfinite(bound),"residual certificate")
    return dict(residual=residual_norm,reference=ref_norm,difference=difference,bound=bound)


def audit(native,data,groups,p,hi,s,archive):
    mismatch = 0
    total = np.zeros((241,241)),np.zeros(241)
    record = {}
    def certify(stage):
        record[stage] = residual(total,archive[s+"_paired_"+stage],archive[s+"_mixed_"+stage])
    for j,take in enumerate(groups):
        x = data.x[take]
        mismatch += packet_diff(native,x,p,hi)
        design,prob = features(x,p,hi,"paired")
        change = moment(design,data.y[take]-prob)
        apply(total,change,1)
        if j==3:
            removed = change
            certify("half")
    certify("complete")
    apply(total,removed,-1)
    certify("removed")
    return dict(packet_mismatches=mismatch,certificate=record)


def train(repo,relay,reduction,compact,folder):
    start = perf_counter()
    lock,original,saved,constants,previous = bind(relay,reduction,compact)
    check(lock==json.loads((HERE/"source.json").read_text()),"source drift")
    data = load(repo,"train")
    check(data.meta==original["inputs"] and np.array_equal(saved["histories"],data.histories),"input")
    groups = assignment(data)
    clock = dict(read=perf_counter()-start,threads={k:os.environ.get(k) for k in
                 ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS")})
    check(all(v=="1" for v in clock["threads"].values()),"single thread")
    start = perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    native = Native()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    clock.update(build_wall=perf_counter()-start,
                 compiler_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                 load_start=os.getloadavg())
    rng = np.random.default_rng(2412893)
    archive,order,checks = {},{},{}
    for seed in SEEDS:
        s = str(seed)
        p = {k:np.ascontiguousarray(x,dtype=float) for k,x in extract(saved,seed,"mlp").items()}
        hi = constants[s+"_limits"]
        order[s],clock[s] = [],[]
        for rep in range(3):
            plan = rng.permutation(ARMS).tolist()
            order[s].append(plan)
            results = {}
            for arm in plan:
                states,results[arm] = execute(native,data,groups,p,hi,arm)
                for stage,state in states.items():
                    prefix = f"{seed}_{arm}_{stage}"
                    arrays = ({prefix+"_"+k:x for k,x in state.items()} if isinstance(state,dict)
                              else {prefix:state})
                    for key,x in arrays.items():
                        check(np.isfinite(x).all(),"nonfinite")
                        if key in archive:
                            check(np.array_equal(archive[key],x),"repeat")
                        else:
                            archive[key] = x
                        if arm in ("full","paired") and stage!="rebuilt":
                            check(np.array_equal(x,previous[key]),"prior control")
            clock[s].append(results)
            print(s,rep,file=sys.stderr,flush=True)
        start = perf_counter()
        checks[s] = audit(native,data,groups,p,hi,s,archive)
        clock["audit_"+s] = perf_counter()-start
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"updates.npz",**archive)
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    clock["load_end"] = os.getloadavg()
    (folder/"train.json").write_text(json.dumps(clock,indent=1,sort_keys=True))
    return dict(source=lock,checks=checks,order=order,stamp=stamp(archive),inputs=data.meta,
                rows=[len(g) for g in groups])


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
