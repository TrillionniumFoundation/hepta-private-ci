"""Exploratory, interleaved single-thread comparison after the main benchmark.

Direct designs are deterministic. Repetition estimates timing variance, not
additional statistical observations. The same validation set calibrates all
temperature scales, including a supplementary calibration for Adam.
"""
import sys
from pathlib import Path
from time import perf_counter, thread_time
import json

import numpy as np
from scipy.optimize import minimize_scalar
from threadpoolctl import threadpool_limits
import experiment as exp
import trajectory_edit as edit

sys.path.insert(0, str(Path(__file__).resolve().parent/"native_cpu"))
import bench
from layer import Native, forward


def fit(kind, seed, data, engine):
    (x,y,_),(valid,labels,_),(test,trues,_) = data
    tic, cpu = perf_counter(),thread_time()
    if kind=="adam":
        _,p,_,(v,t,_) = bench.fit(engine,"digits",data,seed)
        z = minimize_scalar(lambda a: exp.ce(a*v,labels),bounds=(0,100),method="bounded").x
        p["out"] *= z
        p["bias"] *= z
        t = t*z
    else:
        p,_ = edit.fit(kind,seed,x,np.eye(10)[y],valid,labels)
        edit.scores(p,valid)
        t = edit.scores(p,test)
    wall, thread = perf_counter()-tic,thread_time()-cpu
    # All 730-parameter models must be directly executable by the same kernel.
    check = forward(engine,p,test)[0] if "win" in p else test.reshape(len(test),-1)@p["out"]+p["bias"]
    np.testing.assert_allclose(check,t,rtol=0,atol=2e-8)
    result = dict(seed=seed,kind=kind,s=wall,cpu=thread,parameters=sum(w.size for w in p.values()),
                  test=exp.metrics(check,trues,None),error=float(abs(check-t).max()))
    return result


def main():
    dat = exp.load_data("digits")
    tic = perf_counter()
    engine = Native()
    out = dict(compile_s=perf_counter()-tic,blocks=[])
    kinds = ["adam","poles","inverse","flat"]
    for seed in [7,*exp.SEEDS]:
        block = {}
        for k in np.random.default_rng(seed+9013).permutation(kinds).tolist():
            block[k] = fit(k,seed,dat,engine)
        if seed!=7:
            out["blocks"].append(block)
    for k in kinds:
        rows = [b[k] for b in out["blocks"]]
        times = np.array([r["s"] for r in rows])
        ratio = np.array([b["adam"]["s"]/b[k]["s"] for b in out["blocks"]])
        cpu = np.array([b["adam"]["cpu"]/b[k]["cpu"] for b in out["blocks"]])
        out[k] = dict(mean_acc=float(np.mean([r["test"]["acc"] for r in rows])),
                      mean_ce=float(np.mean([r["test"]["ce"] for r in rows])),
                      median_s=float(np.median(times)), median_speed=float(np.median(ratio)),
                      speed_range=[float(min(ratio)),float(max(ratio))], median_cpu=float(np.median(cpu)))
        print(k,out[k],flush=True)
    Path("paired.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
