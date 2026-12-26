"""Use new B base models. No feedback or calibration target participates in fitting B."""
import json
import os
from pathlib import Path
import resource
import sys
from time import perf_counter,process_time

import numpy as np

from ..corpus import load
from ..fit import SEEDS,fit,stamp
from ..model import check
from ..native_edit.native import Native
from ..native_edit.update import elapsed,execute as control
from ..reduction.edit.adapt import assignment
from ..reduction.tree import limits,parts
from .lock import HERE,bind
from .update import ARMS,audit,execute


def split(data):
    check(len(data.half)==len(data.histories)==16142,"history overlap")
    b = np.flatnonzero(data.half==1)
    check(len(b)==7938,"B")
    order = np.random.default_rng(2412895).permutation(b)
    fit_ids,cal_ids = order[:3969],order[3969:]
    base = np.flatnonzero(np.isin(data.ids,fit_ids))
    calibration = np.flatnonzero(np.isin(data.ids,cal_ids))
    groups = assignment(data)
    covered = np.concatenate((base,calibration,*groups))
    check(np.array_equal(np.sort(covered),np.arange(len(data.x))),"steps")
    owners = [np.unique(data.ids[g]) for g in (base,calibration,*groups)]
    check(np.array_equal(np.sort(np.concatenate(owners)),np.arange(len(data.half))),"dialogue overlap")
    names = ("train","calibration",*[str(i) for i in range(8)])
    meta = {k:dict(dialogues=len(d),steps=len(g),stamp=stamp({"dialogues":d,"rows":g}))
            for k,g,d in zip(names,(base,calibration,*groups),owners,strict=True)}
    return base,calibration,groups,meta


def train(repo,folder):
    source = bind()
    check(source==json.loads((HERE/"source.json").read_text()),"code")
    start = perf_counter()
    data = load(repo,"train")
    base,calibration,groups,meta = split(data)
    clock = dict(read=perf_counter()-start,threads={k:os.environ.get(k) for k in
                 ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS")})
    check(all(v=="1" for v in clock["threads"].values()),"single thread")
    start = perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    native = Native()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    clock.update(build_wall=perf_counter()-start,
                 compiler_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                 load_start=os.getloadavg())
    rng = np.random.default_rng(2412896)
    archive = dict(histories=data.histories)
    audits,bases,orders = {},{},{}
    for seed in SEEDS:
        s = str(seed)
        start = process_time(),perf_counter()
        initial,_,info = fit(data,base,seed,None)
        p = {k:np.ascontiguousarray(v,float) for k,v in initial.items()}
        hi = limits(parts(data.x[base].astype(float),p)[1])
        clock[s+"_base"] = elapsed(start)
        bases[s] = info
        archive[s+"_limits"] = hi
        archive.update({s+"_base_"+k:v for k,v in p.items()})
        orders[s],clock[s] = [],[]
        for rep in range(3):
            plan = rng.permutation(ARMS).tolist()
            orders[s].append(plan)
            states,times = {},{}
            for arm in plan:
                if arm=="calibrated":
                    states[arm],times[arm],spectrum = execute(native,data,calibration,groups,p,hi)
                else:
                    states[arm],times[arm] = control(native,data,groups,p,hi,arm)
                for stage,row in states[arm].items():
                    tag = f"{seed}_{arm}_{stage}"
                    arrays = ({tag+"_"+k:x for k,x in row.items()} if isinstance(row,dict)
                              else {tag:row})
                    for k,x in arrays.items():
                        check(np.isfinite(x).all(),"finite")
                        if k in archive:
                            check(np.array_equal(archive[k],x),"repeat")
                        else:
                            archive[k] = x
            clock[s].append(times)
            digest = stamp(dict(values=spectrum[0],basis=spectrum[1]))
            if not rep:
                bases[s]["spectrum"] = digest
            else:
                check(digest==bases[s]["spectrum"],"spectrum")
            print(s,rep,file=sys.stderr,flush=True)
        start = perf_counter()
        audits[s],stress = audit(native,data,groups,p,hi,spectrum,states)
        archive.update({s+"_stress_"+k:v for k,v in stress.items()})
        clock[s+"_audit"] = perf_counter()-start
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"updates.npz",**archive)
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    clock["load_end"] = os.getloadavg()
    (folder/"train.json").write_text(json.dumps(clock,sort_keys=True,indent=1))
    return dict(source=source,checks=audits,order=orders,stamp=stamp(archive),inputs=data.meta,
                assignment=meta,bases=bases)


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
