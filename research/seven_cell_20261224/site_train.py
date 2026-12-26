"""Two time-ordered rounds. Each learner gets its own parent, proposal and selection."""
import json
from pathlib import Path
import sys
import time

import numpy as np
import scipy
from scipy.optimize import lsq_linear

from room_data import check, digest, encode
from site_data import HERE, read
from site_native import BASE, Q, Native, bound, keep


def model(k,g,theta):
    return dict(name=f"cell:{k}-{g}",theta=theta)


def same_content(a,b):
    def strip(t):
        return {k:v for k,v in t.items() if k!="receipts"}
    check(a["heads"]==b["heads"] and a["encoder"]==b["encoder"] and
          [strip(t) for t in a["records"]]==[strip(t) for t in b["records"]],"one vs many")


def fit_box(records):
    design = np.array([r["phi"] for r in records],dtype=np.float64)/Q
    outcome = np.array([r["label"] for r in records],dtype=np.float64)/Q
    lo = np.array([-1.]*24+[.25])
    hi = np.array([1.]*24+[.75])
    r = lsq_linear(design,outcome,bounds=(lo,hi),method="bvls",tol=1e-12,max_iter=1000)
    gradient = design.T@(design@r.x-outcome)
    norm = float(np.max(np.abs(r.x-np.clip(r.x-gradient,lo,hi))))
    check(r.success and np.isfinite(r.x).all() and norm<1e-7,"box optimality check")
    return np.rint(Q*r.x).astype(np.int64).tolist(),dict(
        optimality=norm,status=int(r.status),iterations=int(r.nit),rank=int(np.linalg.matrix_rank(design)))


def train(runtime,source,root):
    active = {name:model(name,0,BASE) for name in ("gradient","box")}
    events = []
    n = pos = 0
    for gen in (1,2):
        start = time.monotonic_ns()
        rows = bound(source,f"a{gen}.json")
        labels = bound(source,f"a{gen}_outcomes.json")
        check(len(rows)==len(labels)==128,"train count")
        parent = active["gradient"]
        current = parent
        box = []
        trajectory = []
        for step in range(8):
            name = f"a{gen}-{step}"
            batch = rows[step*16:(step+1)*16]
            report = runtime.heads(name,batch,[current,active["box"]])
            grad = []
            for j,sample in enumerate(batch):
                y = labels[step*16+j]
                fg = runtime.feature(sample,current,report,j,0)
                fb = runtime.feature(sample,active["box"],report,j,1)
                check(fg["phi"]==fb["phi"],"geometry invariant")
                grad.append(dict(fg,label=Q*y))
                box.append(dict(fb,label=Q*y))
                n += 1
                pos += y
            updated = runtime.update(name,current["theta"],parent["theta"],grad)
            current = model("gradient",gen if step==7 else f"{gen}-step{step+1}",updated)
            trajectory.append(digest(encode(current)))
        coefficients,solver = fit_box(box)
        candidates = {"gradient":current,"box":model("box",gen,coefficients)}
        models = [active["gradient"],current,active["box"],candidates["box"]]
        keep(root/f"b{gen}-entrants.json",encode(models))
        vals = bound(source,f"b{gen}.json")
        check(len(vals)==64 and rows[-1]["row"]+17==vals[0]["row"],"validation chronology")
        shared = runtime.heads(f"b{gen}-shared",vals,models,trials=(gen==1))
        isolated = runtime.heads(f"b{gen}-isolated",vals,models,separate=True)
        same_content(shared,isolated)
        answers = bound(source,f"b{gen}_outcomes.json")
        losses = [sum((r["scores"][i]-Q*y)**2 for r,y in zip(shared["records"],answers,strict=True))
                  for i in range(4)]
        stages = {}
        for i,k in enumerate(("gradient","box")):
            old,new = losses[i*2:i*2+2]
            change = new<old
            result = candidates[k] if change else active[k]
            stages[k] = dict(parent=active[k],candidate=candidates[k],selected=result,
                             selected_head=shared["heads"][i*2+int(change)],
                             parent_q48=old,candidate_q48=new,
                             decision="Adopt" if change else "NoUpdate")
            active[k] = result
        event = dict(generation=gen,stages=stages,box_solver=solver,steps=trajectory,
                     train_first=rows[0]["row"],validation_first=vals[0]["row"],
                     validation_digest=digest(encode(shared)),elapsed_ns=time.monotonic_ns()-start)
        keep(root/f"event-{gen}.json",encode(event))
        events.append(event)
    check(n==256,"training scope")
    final = dict(models=[active["gradient"],active["box"],model("half",0,BASE)],
                 positive=pos,samples=n,frequency_q24=round((pos+1)*Q/(n+2)),
                 heads=[events[-1]["stages"][k]["selected_head"] for k in ("gradient","box")])
    keep(root/"selected.json",encode(final))
    return dict(stages=events,selected=final,selection=digest(encode(final)))


if __name__=="__main__":
    t0 = time.monotonic_ns()
    pin = read(HERE/"site_pin.json")
    for k,h in pin["files"].items():
        check(digest((HERE/k).read_bytes())==h,"pinned source")
    where = Path(sys.argv[4])
    rt = Native(where,Path(sys.argv[1]),Path(sys.argv[2]),pin["exe"])
    report = train(rt,Path(sys.argv[3]),where)
    report.update(native=rt.finish(),numpy=np.__version__,scipy=scipy.__version__,
                  elapsed_ns=time.monotonic_ns()-t0,design=digest((HERE/"site_pin.json").read_bytes()))
    keep(where/"training.json",encode(report))
    sys.stdout.buffer.write(encode(report))
