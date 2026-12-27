"""Matched menu readouts on a third disjoint block. Reuse measurements only for validation."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as clock
import numpy as np

from massive_cell import demonstrations,respond
from massive_data import FRONT,N,ROOT,checked,dataset,unpack
from massive_match_fit import (TYPES,choose,fixed_steps,grid,identical,once,scoring,spectrum)
from massive_panel import LANG,body,digest,order,require
from massive_prior import (SECOND,external,matrix,measure,panels,score_dev)
from massive_step import difference

THIRD = "4435b35e877f056168c54bdcd41535dbacb23593ed129f1dc3d07e778e0d5f1a"
SAMPLE = "4da89ee2f653a385625faefdb8a4b3b09c531b67552fa422c4bababbe21cc928"


def third(task):
    data = external(task)
    meta = checked(ROOT/"massive_t.json",THIRD)
    desc = meta["third"]
    keys = desc["selection"]
    ids = [str(k) for k,j in keys]
    first = {str(r[1]) for r in task.examples}
    second = {str(k) for k,j in data.description["selection"]}
    require(meta["prior"]==SECOND and digest(desc)==SAMPLE and len(set(ids))==len(ids)==213 and
            not (first|second)&set(ids) and sorted(ids,key=order)==ids,"disjoint identifiers")
    m = desc["count"]
    require(m==len(ids)*10==2130 and desc["exact"]==desc["normalized"] and
            set(desc["exact"])==set("01") and len(desc["exact"])==m,"shape")
    raw = unpack(ROOT,"massive_t_features",meta["streams"]["features"],(m,63),"i1",True)
    prior = np.array([v=="1" for v in desc["exact"]])
    require(np.max(abs(raw.astype(int)))<=124 and prior.sum()==31,"quantization")
    return replace(data,description=desc,examples=matrix(raw),y=np.repeat([j for k,j in keys],10),
                   language=np.tile(np.arange(10),len(ids)),earlier=prior,exact=prior)


def calibration(task,data,demo):
    r,y = demo.admit(15,7)
    require(r.max()<N and len(y)==114,"sample")
    return data.x[r],y,data.p,data.x[N:FRONT],task.action[N:FRONT],task.owner


def select(args):
    reports = {k:grid(k,*args) for k in TYPES}
    z,y,p = args[:3]
    fits = {k:once(k,reports[k]["chosen"],z,y,p) for k in TYPES}
    pair = reports["R"]["chosen"]
    w,first,trace = identical(z,y,p,pair,fits["R"][0])
    fits.update(G=(w,None),G1=(first,None),P=(p,None))
    return reports,fits,trace


def rotations(keys,count=11):
    for t in range(count):
        shift = t%len(keys)
        a = keys[shift:]+keys[:shift]
        yield a if (t//len(keys))%2==0 else a[::-1]


def timings(args,reports,trace):
    z,y,p,dev,truth,owner = args
    pair = reports["R"]["chosen"]
    def one(k):
        if k=="G":
            return fixed_steps(z,y,p,pair,trace["steps"])
        return once(k,reports[k]["chosen"],z,y,p)
    def run(k):
        if k=="spectrum":
            start = clock()
            spec = spectrum(z,y,pair[0])
            end = clock()
            require(spec[2]==trace["rate"],"spectrum")
            return [end-start]
        if k.startswith("grid_"):
            method = k[-1]
            start = clock()
            scores = grid(method,*args)
            end = clock()
            require(scores==reports[method],"search")
            return [end-start]
        start = clock()
        fit = one(k)
        mid = clock()
        value = score_dev(scoring(fit,dev),truth,owner)
        end = clock()
        require(value[:2]==reports["R" if k=="G" else k]["score"],"fixed retrain")
        return [mid-start,end-start]
    keys = (*TYPES,"G","spectrum",*("grid_"+k for k in TYPES))
    raw = {k:[] for k in keys}
    for k in keys:
        run(k)
    schedule = list(rotations(keys))
    for row in schedule:
        for k in row:
            raw[k].append(run(k))
    stats = {k:list(map(median,zip(*values,strict=True))) for k,values in raw.items()}
    return dict(ns=raw,median=stats,order=schedule,numpy=np.__version__,python=sys.version.split()[0])


def evaluate(measured=None):
    task,bank = dataset()
    demo = demonstrations(task,bank)["center"]
    data = third(task)
    args = calibration(task,data,demo)
    reports,fits,trace = select(args)
    selected = choose(reports)
    if measured is None:
        measured = timings(args,reports,trace)
    else:
        verify_timing(measured)
    outputs = {k:respond(scoring(model,data.examples),task.owner) for k,model in fits.items()}
    subsets = panels(data,demo)
    results = measure(task,data,subsets,outputs,"R")
    changes = {k:difference(data,outputs["R"],v) for k,v in outputs.items() if k!="R"}
    for k,v in outputs.items():
        results[k]["disagreements"] = int(np.count_nonzero(outputs["R"]!=v))
    def success(k,group):
        return results[k]["score"][group][1]
    delta = [success("R",s)-success(selected,s) for s in ("new","seen")]
    learn = success("R","new")-success("P","new")
    speeds = measured["median"]
    faster = speeds["R"][1]<speeds[selected][1]
    record = dict(source=THIRD,counts={k:int(v.sum()) for k,v in subsets.items()},langs=LANG,
                  grid=reports,chosen=selected,gradient=trace,results=results,pairs=digest(changes),
                  advantage=delta,learn=learn,faster=faster,passed=(min(delta)>=0 and learn>0 and faster))
    return record,changes,measured


def verify_timing(measured):
    keys = (*TYPES,"G","spectrum",*("grid_"+k for k in TYPES))
    require(set(measured["ns"])==set(keys)==set(measured["median"]),"methods")
    require(measured["order"]==[list(k) for k in rotations(keys)],"schedule")
    for key in keys:
        samples = measured["ns"][key]
        n = 2 if key in (*TYPES,"G") else 1
        require(len(samples)==11 and all(len(row)==n and 0<row[0]<=row[-1] and
                all(type(i) is int for i in row) for row in samples),"measurements")
        require(measured["median"][key]==list(map(median,zip(*samples,strict=True))),"median")


if __name__=="__main__":
    dest = Path(sys.argv[1])
    saved = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv)>2 else None
    for key,v in zip(("match","match_pairs","match_clock"),evaluate(saved),strict=True):
        raw = body(v)+b"\n"
        name = "massive_"+key+".json"
        with (dest/name).open("xb") as f:
            f.write(raw)
        print(name,len(raw),sha256(raw).hexdigest(),flush=True)
