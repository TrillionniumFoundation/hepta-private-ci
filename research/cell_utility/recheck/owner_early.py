"""Shared-process timing for direct, actual first-fit, and hindsight step counts."""
from pathlib import Path
import sys
import time
import io
import contextlib
from statistics import median

import torch
import numpy as np
import json
from owner_fit import check,data,train as direct
from export_native import digest,canonical
from train_native_inventory import train as baseline
from owner_watch import variant


def stats(logits,gold,task):
    v = logits.astype(np.float64)
    if task=="semantic":
        margins = v*(2*gold-1)
        loss = np.logaddexp(0,-margins)
        match = (v>=0)==gold
    else:
        u = v.reshape(len(v),4,7)
        chosen = np.take_along_axis(u,gold[...,None],axis=2)[...,0]
        margins = chosen-np.where(np.eye(7)[gold]>0,-np.inf,u).max(axis=2)
        loss = np.logaddexp.reduce(u,axis=2)-chosen
        match = u.argmax(axis=2)==gold
    return [float(loss.mean()),float(margins.min()),int(match.all(axis=1).sum()),int(match.sum())]


def scores(wire,x):
    def get(key):
        t = wire["tensors"][key]
        return np.frombuffer(bytes.fromhex(t["f32le_hex"]),dtype="<f4").reshape(t["shape"])
    def mul(x,w):
        return np.cumsum(x[:,None,:]*w[None,:,:],axis=2,dtype=np.float32)[:,:,-1]
    return mul(x+mul(mul(x,get("A")),get("B")),get("head.weight"))+get("head.bias")


def run(ref):
    torch.set_num_threads(1)
    variant()
    from watched_adam import train as watched
    from oracle_adam import train as oracle
    rows = {}
    for case in ("semantic1","skill1","semantic0","skill0"):
        path = Path(case+".json")
        task = case[:-1]
        doc,x,y,ids = data(path,task)
        paired = ref["paired"][case]
        check(digest(path.read_bytes())==paired["shared"]["input_sha256"],"input")
        trial = dict(full=[],metrics={},hashes={})
        rows[case] = trial
        steps = None
        def call(name,j):
            nonlocal steps
            dest = Path(case+"-"+str(j)+"-"+name)
            methods = dict(early=watched,direct=direct,oracle=oracle,baseline=baseline)
            args = [path,dest,task]+([steps] if name=="oracle" else [])
            with contextlib.redirect_stdout(io.StringIO()):
                t = time.perf_counter_ns()
                methods[name](*args)
                elapsed = time.perf_counter_ns()-t
            report = json.loads((dest/"training-result.json").read_bytes())
            digest_id = report["parameter_sha256"]
            if name=="early":
                n = report["receipt"]["steps"]
                if steps is None:
                    steps = n
                check(steps==n and 0<n<=600,"step drift")
            if name in ("early","oracle"):
                check(report["receipt"]["sample_presentations"]==steps*32,"counter")
            if name in ("baseline","direct"):
                check(paired["methods"]["adam" if name=="baseline" else "direct"]==digest_id,"prior")
            wire = json.loads((dest/(task+".native.json")).read_bytes())
            check(report["source_ids"]==wire["lineage_sources"]==sorted(ids),"sources")
            check(trial["hashes"].setdefault(name,digest_id)==digest_id==wire["parameter_sha256"],"identity")
            m = stats(scores(wire,x),y,task)
            check(m[2]==report["correct"],"typed")
            check(m==trial["metrics"].setdefault(name,m),"outputs")
            if name=="oracle":
                check(digest_id==trial["hashes"]["early"],"different trajectory")
            return elapsed
        trial["fixed600_ns"] = call("baseline",0)
        methods = ["early","direct","oracle"]
        for j in range(7):
            order = methods[j%3:]+methods[:j%3]
            trial["full"].append({n:call(n,j) for n in order})
        trial["steps"] = steps
        trial["medians"] = {n:median(t[n] for t in trial["full"][1:]) for n in methods}
    return dict(torch=torch.__version__,numpy=np.__version__,rows=rows,production=False)


if __name__=="__main__":
    print(canonical(run(json.loads(Path("reference.json").read_bytes()))).decode())
