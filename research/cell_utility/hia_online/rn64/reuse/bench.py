"""Matched inputs, one-shot and several cases in each fresh HIA process."""
import os
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import monotonic_ns

import numpy as np
from budget159.dominance.replay import models
from budget159.shared.fit import adam,direct
from budget159.shared.train import parse,save
from budget159.writeback.compile import project
from ..ldl import check as original
from ..learn.core import frames
from ..learn.solve import packet,fixture,system
from .check import build,prepare,EXPORTS,read,HERE,require


def batch(kernel,entries,common):
    from hepta.hia_agent_runner import run_native_batch
    _,image,sigs = kernel
    options = dict(original.LIMITS,foreign_buffer_exports=EXPORTS if common else original.EXPORTS)
    cid = read(HERE,"lock.json")["image"] if common else original.MACHINE
    result = run_native_batch(image,sigs,entries,**options)
    require(result["status"]=="returned" and result["termination_confirmed"] and
            result["returncode"]==0,"native")
    rep = result["report"]
    require(rep["complete"] and rep["completed_cases"]==len(entries) and rep["artifact_sha256"]==cid,
            "workload")
    for j,(entry,row,snap) in enumerate(zip(entries,rep["observations"],result["buffer_snapshots"],strict=True)):
        expected = entry["expected"]
        require(not row.get("mismatch") and {k:row[k] for k in expected}==expected,"row")
        require(snap==dict(case=j,buffers=expected["buffers"]),"snapshot")
    return dict(wall_ns=int(result["wall_ns"]),native_ns=int(rep["total_native_ns"]))


def timings(a,root):
    original.pins(root)
    with models(a) as (assets,_),TemporaryDirectory(dir=a.out) as tmp:
        rows,bound = frames(a,assets)
        kernels = dict(old=original.build(root,Path(tmp)),common=build(root,Path(tmp))[0])
        jobs = {k:[] for k in kernels}
        for n in (1,2,4,8):
            full = fixture(packet(*system(rows[:n])))
            small = prepare(rows[:n])
            require(full[1][1:]==small[1][1:],"targets")
            jobs["old"].append(full[0])
            jobs["common"].append(small[0])
        x = np.frombuffer(small[1][2],dtype="<f8").reshape(3,53)[:,:49]
        require(np.max(np.abs(project(x,bound)-direct(rows,bound)))<4.e-14,"previous fit")
        host = {"direct":direct,"adam":adam}
        single,multiple = [],[]
        for i in range(12):
            order = ("old","common","direct","adam")
            # Even cycles place old before common, odd cycles reverse. Rotate pairs together.
            if i%2:
                order = ("common","old","adam","direct")
            if (i//2)%2:
                order = order[2:]+order[:2]
            item = {}
            for k in order:
                if k in host:
                    t = monotonic_ns()
                    v = host[k](rows,bound)
                    item[k] = dict(wall_ns=monotonic_ns()-t)
                    require(np.isfinite(v).all(),"finite")
                else:
                    item[k] = batch(kernels[k],jobs[k][-1:],k=="common")
            single.append(item)
        for i in range(5):
            order = ("old","common") if i%2==0 else ("common","old")
            multiple.append({k:batch(kernels[k],jobs[k]*2,k=="common") for k in order})
        save(a.out,"timing.json",dict(single=single,eight=multiple))
        def compare(series,tag):
            ratios = [q["old"][tag]/q["common"][tag] for q in series]
            return dict(faster=sum(x>1 for x in ratios),median_ratio=median(ratios))
        summary = {k:{tag:compare(data,tag) for tag in ("wall_ns","native_ns")}
                   for k,data in (("single",single),("eight",multiple))}
        check = summary["single"]["native_ns"]
        old,new = [median(q[k]["native_ns"] for q in single) for k in ("old","common")]
        summary["passed"] = check["faster"]>=10 and new<old
        save(a.out,"comparison.json",summary)
    original.pins(root)


if __name__=="__main__":
    timings(parse(),Path(os.environ["HN"]))
